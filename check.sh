#!/bin/sh
set -eu
status=0
if [ "$(aws configure get region --profile commercemind)" = ap-southeast-2 ] &&
   aws sts get-caller-identity --profile commercemind --no-cli-pager >/dev/null; then
    echo "AWS identity verified (Sydney)"
else
    echo "Check AWS login and region"
    status=1
fi
if databricks current-user me --profile commercemind >/dev/null; then
    echo "Databricks workspace identity verified"
else
    echo "Check Databricks login"
    status=1
fi
exit "$status"
