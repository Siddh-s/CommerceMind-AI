"""Check the original Kaggle archive, then stage immutable S3 objects."""
import base64, csv, hashlib, json, os, subprocess, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.update(AWS_PROFILE='commercemind', AWS_REGION='ap-southeast-2')
root=Path('local/olist')
bucket=Path('local/bucket').read_text().strip()
if not bucket.startswith("commercemind-orders-") or not bucket.replace("-", "").isalnum():
    raise ValueError("Expected a dedicated commercemind-orders-* bucket in local/bucket")
prefix='raw/olist/v1/'
def sha(path):
    with path.open('rb') as f:
        return base64.b64encode(hashlib.file_digest(f,'sha256').digest()).decode()
def inspect():
    files={}
    with zipfile.ZipFile(root/'data.zip') as z:
        assert len(z.namelist())==9
        for name in z.namelist():
            assert name==Path(name).name and name.endswith('.csv')
            path=Path(z.extract(name,root))
            with path.open(encoding='utf-8-sig',newline='') as f:
                reader=csv.reader(f,strict=True)
                fields=next(reader)
                count=0
                for row in reader:
                    if len(row)!=len(fields): raise ValueError((name,reader.line_num))
                    count+=1
            files[name]=dict(rows=count,fields=fields,sha=sha(path))
            print(name,count)
    return dict(bucket=bucket,prefix=prefix,files=files,archive=sha(root/'data.zip'))

def stage(name):
    path=root/name
    args=['--bucket',bucket,'--key',prefix+name]
    digest=sha(path)
    result=subprocess.run(['aws','s3api','put-object',*args,'--body',str(path),'--if-none-match','*','--checksum-sha256',digest],capture_output=True)
    if result.returncode and b'PreconditionFailed' not in result.stderr: raise RuntimeError(result.stderr)
    remote=subprocess.check_output(['aws','s3api','head-object',*args,'--checksum-mode','ENABLED','--query','ChecksumSHA256','--output','text']).decode().strip()
    if remote!=digest: raise ValueError(name)
    print('Verified',name,flush=True)
if __name__=='__main__':
    import sys
    manifest=inspect()
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if '--upload' in sys.argv:
        flags=json.loads(subprocess.check_output(['aws','s3api','get-public-access-block','--bucket',bucket]))['PublicAccessBlockConfiguration']
        assert len(flags)==4 and all(flags.values())
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(stage,['data.zip',*manifest['files']]))
