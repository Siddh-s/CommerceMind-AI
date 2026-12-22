"""Run a one-file S3 read in Databricks using a five-minute private link."""
import base64, json, os, secrets, subprocess, time
from pathlib import Path
os.environ.update(AWS_PROFILE='commercemind',AWS_REGION='ap-southeast-2',DATABRICKS_CONFIG_PROFILE='commercemind')
def db(*args, data=None):
    return json.loads(subprocess.check_output(['databricks',*args,'-o','json'],input=data) or b'{}')
def aws(*args):
    return subprocess.check_output(['aws',*args]).strip()
bucket=Path('local/bucket').read_text().strip()
key='raw/orders/batch=001/orders.csv'
digest=aws('s3api','head-object','--bucket',bucket,'--key',key,'--checksum-mode','ENABLED','--query','ChecksumSHA256','--output','text').decode()
assert len(base64.b64decode(digest,validate=True))==32
scope='commercemind-'+secrets.token_hex(6)
path='/Users/'+db('current-user','me')['userName']+'/'+scope
code="""# Databricks notebook source
import requests, hashlib, base64, json, os
url=dbutils.secrets.get(scope='SCOPE',key='link').strip()
try:
    r=requests.get(url,timeout=15,allow_redirects=False)
except Exception as err:
    dbutils.notebook.exit('Network failure: '+type(err).__name__)
if r.status_code!=200:
    dbutils.notebook.exit('HTTP '+str(r.status_code))
assert base64.b64encode(hashlib.sha256(r.content).digest()).decode()=='DIGEST'
folder='/Volumes/workspace/commercemind/landing/direct/batch=001'
os.makedirs(folder,exist_ok=True)
target=folder+'/orders.csv'
if not os.path.exists(target):
    with open(target,'wb') as f: f.write(r.content)
with open(target,'rb') as f: assert f.read()==r.content
dbutils.notebook.exit('Verified direct S3 read: '+str(len(r.content))+' bytes')
""".replace('SCOPE',scope).replace('DIGEST',digest)
db('secrets','create-scope',scope)
try:
    db('workspace','import',path,'--format','SOURCE','--language','PYTHON','--content',base64.b64encode(code.encode()).decode())
    db('secrets','put-secret',scope,'link',data=aws('s3','presign','s3://'+bucket+'/'+key,'--expires-in','300'))
    job=dict(run_name='CommerceMind direct S3 check',timeout_seconds=270,tasks=[dict(task_key='orders',notebook_task=dict(notebook_path=path))])
    run=str(db('jobs','submit','--no-wait','--json',json.dumps(job))['run_id'])
    print('Run',run,flush=True)
    for _ in range(55):
        result=db('jobs','get-run',run)
        if result['state']['life_cycle_state'] in ('TERMINATED','SKIPPED','INTERNAL_ERROR'):
            print(result['state']['life_cycle_state'],result['state'].get('result_state'))
            info=db('jobs','get-run-output',str(result['tasks'][0]['run_id']))
            msg=info.get('notebook_output',{}).get('result','')
            print(msg[:100] if msg.startswith(('Verified','HTTP','Network failure')) else info.get('error','No result').split(':')[0][:100])
            if not msg.startswith('Verified'): raise SystemExit(1)
            break
        time.sleep(5)
    else: raise TimeoutError
finally:
    db('secrets','delete-scope',scope)
