#!/usr/bin/env bash
# Exit 1 on collection errors, 2 on drift, 3 when no role activity is available.
set -euo pipefail
REGION="${AWS_REGION:-us-east-1}"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
[[ "$ACCOUNT" =~ ^[0-9]{12}$ ]]
ROLE=cloudguard-process-upload-role
POLICY="arn:aws:iam::$ACCOUNT:policy/cloudguard-process-upload-s3-scoped"
TRAIL="cloudguard-cloudtrail-$ACCOUNT"
WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT
VERSION=$(aws iam get-policy --policy-arn "$POLICY" --query Policy.DefaultVersionId --output text)
aws iam get-policy-version --policy-arn "$POLICY" --version-id "$VERSION" \
  --query PolicyVersion.Document --output json > "$WORKDIR/policy.json"
aws iam list-attached-role-policies --role-name "$ROLE" --query 'AttachedPolicies[].PolicyArn' --output json > "$WORKDIR/attached.json"
aws iam list-role-policies --role-name "$ROLE" --query PolicyNames --output json > "$WORKDIR/inline.json"
echo "Checking policy $VERSION against seven days of regional S3 data events"
# A rolling week can touch eight UTC dates. Filter by eventTime after download.
for i in {0..7}; do
  DAY=$(date -u -d "-$i days" +%Y/%m/%d)
  aws s3 cp "s3://$TRAIL/AWSLogs/$ACCOUNT/CloudTrail/$REGION/$DAY/" "$WORKDIR/" \
    --recursive --quiet --exclude '*' --include '*.json.gz'
done
python3 "$(dirname "$0")/compare-s3-scope.py" "$WORKDIR" "$ACCOUNT"
