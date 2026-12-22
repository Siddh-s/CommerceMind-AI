"""Launch a bounded, one-off Databricks job. The signed URL never enters job parameters."""
import base64,json,secrets,time,subprocess
from stage_olist import root,bucket,prefix,os,Path
os.environ['DATABRICKS_CONFIG_PROFILE']='commercemind'
def db(*args,data=None):
    return json.loads(subprocess.check_output(['databricks',*args,'-o','json'],input=data) or b'{}')
manifest=json.loads((root/'manifest.json').read_text())
scope='olist-'+secrets.token_hex(6)
path='/Users/'+db('current-user','me')['userName']+'/CommerceMind_Bronze_'+scope
db('workspace','import',path,'--format','SOURCE','--language','PYTHON','--content',base64.b64encode(Path('bronze.py').read_bytes()).decode())
db('secrets','create-scope',scope)
try:
    link=subprocess.check_output(['aws','s3','presign',f's3://{bucket}/{prefix}data.zip','--expires-in','600']).strip()
    db('secrets','put-secret',scope,'link',data=link)
    task=dict(task_key='bronze',notebook_task=dict(notebook_path=path,base_parameters=dict(scope=scope,manifest=json.dumps(manifest))))
    job=dict(run_name='CommerceMind Olist Bronze',timeout_seconds=900,tasks=[task])
    run=str(db('jobs','submit','--no-wait','--json',json.dumps(job))['run_id'])
    print('Run',run,flush=True)
    for _ in range(185):
        result=db('jobs','get-run',run)
        if result['state']['life_cycle_state'] in ('TERMINATED','SKIPPED','INTERNAL_ERROR'):
            info=db('jobs','get-run-output',str(result['tasks'][0]['run_id']))
            if result['state'].get('result_state')!='SUCCESS':
                print(info.get('error','Failed').split('https:')[0][:900])
                raise SystemExit(1)
            counts=json.loads(info['notebook_output']['result'])
            assert len(counts)==9
            print(counts,sum(counts.values()))
            Path('bronze_counts.json').write_text(json.dumps(counts,indent=2,sort_keys=True)+'\n')
            break
        time.sleep(5)
    else: raise TimeoutError
finally:
    db('secrets','delete-scope',scope)
