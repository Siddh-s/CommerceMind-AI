"""One-time setup for a dedicated read-only Unity Catalog connection."""
import json
import subprocess
import time
from pathlib import Path


def call(*args):
    out = subprocess.check_output([*args, '--profile', 'commercemind',
                                    *(['--output', 'json'] if args[0]=='aws' else ['-o','json'])])
    return json.loads(out or b'{}')


bucket = Path('local/bucket').read_text().strip()
if not bucket.startswith("commercemind-orders-") or not bucket.replace("-", "").isalnum():
    raise ValueError("Expected a dedicated commercemind-orders-* bucket in local/bucket")
name = 'CommerceMindOrdersReader'
credential = 'commercemind_orders_reader'
master = Path('local/uc_role_arn').read_text().strip()
s3 = 'arn:aws:s3:::' + bucket


def policy(*statements):
    return json.dumps(dict(Version='2012-10-17', Statement=statements))


def trust(principals, external):
    return policy(dict(Effect='Allow', Principal={'AWS':principals}, Action='sts:AssumeRole',
                       Condition={'StringEquals':{'sts:ExternalId':external}}))


if __name__ == '__main__':
    import sys
    if '--resume' in sys.argv:
        role = call('aws','iam','get-role','--role-name',name)['Role']['Arn']
        info = call('databricks','storage-credentials','get',credential)['aws_iam_role']
        assert info['role_arn'] == role
    else:
        import uuid
        role = call('aws','iam','create-role','--role-name',name,
                    '--assume-role-policy-document',trust([master],str(uuid.uuid4())))['Role']['Arn']
        print('Role created', flush=True)
        data = dict(name=credential, aws_iam_role=dict(role_arn=role),read_only=True,skip_validation=True)
        info = call('databricks','storage-credentials','create','--json',json.dumps(data))['aws_iam_role']
        time.sleep(15)
    assert info['external_id']
    call('aws','iam','update-assume-role-policy','--role-name',name,
         '--policy-document',trust([master,role],info['external_id']))
    permissions = policy(
        dict(Effect='Allow',Action=['s3:GetBucketLocation','s3:ListBucket'],Resource=s3),
        dict(Effect='Allow',Action='s3:GetObject',Resource=[s3+'/raw/orders',s3+'/raw/orders/*']),
        dict(Effect='Allow',Action='sts:AssumeRole',Resource=role))
    call('aws','iam','put-role-policy','--role-name',name,'--policy-name','ReadOrders',
         '--policy-document',permissions)
    print('Read access configured',flush=True)
    time.sleep(10)
    call('databricks','external-locations','create','commercemind_orders',
         's3://'+bucket+'/raw/orders/',credential,'--read-only')
    print('Location validated')
