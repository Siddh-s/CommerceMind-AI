#!/bin/sh
set -eu
cd "$(dirname "$0")"
export AWS_PROFILE=commercemind AWS_REGION=ap-southeast-2
bucket=$(cat local/bucket)
key=raw/orders/batch=001/orders.csv
hash=$(openssl dgst -sha256 -binary orders.csv | openssl base64 -A)
if [ "$(aws s3api get-public-access-block --bucket "$bucket" --query 'length(values(PublicAccessBlockConfiguration)[?@ == `true`])' --output text)" != 4 ]; then
    echo "Cannot confirm public access is blocked" >&2
    exit 1
fi
if ! aws s3api put-object --bucket "$bucket" --key "$key" --body orders.csv --content-type text/csv --checksum-sha256 "$hash" --if-none-match '*' >/dev/null; then
    echo "No new upload. Checking for an identical existing batch." >&2
fi
remote=$(aws s3api head-object --bucket "$bucket" --key "$key" --checksum-mode ENABLED --query ChecksumSHA256 --output text)
[ "$hash" = "$remote" ] || { echo "Checksum mismatch" >&2; exit 1; }
echo "Verified s3://$bucket/$key"
