#!/bin/sh
set -eu
cd "$(dirname "$0")"
export AWS_PROFILE=commercemind AWS_REGION=ap-southeast-2 DATABRICKS_CONFIG_PROFILE=commercemind
batch=${1:-001}
case "$batch" in *[!0-9]*|'') exit 2;; esac
key="raw/orders/batch=$batch/orders.csv"
dest="dbfs:/Volumes/workspace/commercemind/landing/$key"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/source" "$tmp/check"; rmdir "$tmp"' EXIT
aws s3api get-object --bucket "$(cat local/bucket)" --key "$key" "$tmp/source" >/dev/null
databricks fs mkdir "${dest%/*}"
if ! databricks fs cat "$dest" > "$tmp/check" 2>/dev/null; then
  databricks fs cp "$tmp/source" "$dest"
  databricks fs cat "$dest" > "$tmp/check"
fi
cmp "$tmp/source" "$tmp/check" || { echo "Different file already stored. Use a new batch."; exit 1; }
echo "Verified $dest"
