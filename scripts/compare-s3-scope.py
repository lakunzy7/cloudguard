"""Check the exact Project 1 S3 contract and the role's recorded object calls."""
import gzip
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

folder, account = Path(sys.argv[1]), sys.argv[2]
bucket = f"cloudguard-uploads-{account}"
role = f"arn:aws:iam::{account}:role/cloudguard-process-upload-role"
policy = f"arn:aws:iam::{account}:policy/cloudguard-process-upload-s3-scoped"
expected = {"s3:GetObject": "incoming/", "s3:PutObject": "metadata/incoming/"}
attachments = {policy, "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"}
issues = set()


def values(value):
    return value if isinstance(value, list) else [value]


if set(json.loads((folder / "attached.json").read_text())) != attachments:
    issues.add("managed policy attachments changed")
if json.loads((folder / "inline.json").read_text()):
    issues.add("unexpected inline role policy")
grants = set()
for st in json.loads((folder / "policy.json").read_text())["Statement"]:
    if st["Effect"] != "Allow" or set(st) - {"Sid", "Effect", "Action", "Resource"}:
        issues.add("unreviewed policy statement")
        continue
    for action in values(st["Action"]):
        for resource in values(st["Resource"]):
            grants.add((action, resource))
if grants != {(action, f"arn:aws:s3:::{bucket}/{prefix}*") for action, prefix in expected.items()}:
    issues.add("S3 action, bucket or prefix changed")

end = datetime.now(timezone.utc)
seen, successful = set(), set()
failed = 0
for path in folder.glob("*.json.gz"):
    with gzip.open(path) as stream:
        records = json.load(stream)["Records"]
    for event in records:
        issuer = event["userIdentity"].get("sessionContext", {}).get("sessionIssuer", {})
        if issuer.get("arn") != role or event["eventSource"] != "s3.amazonaws.com" or event.get("eventCategory") != "Data":
            continue
        when = datetime.fromisoformat(event["eventTime"].replace("Z", "+00:00"))
        if not end - timedelta(days=7) <= when <= end or event["eventID"] in seen:
            continue
        seen.add(event["eventID"])
        params = event.get("requestParameters") or {}
        action = "s3:" + event["eventName"]
        if params.get("bucketName") != bucket:
            issues.add("unexpected or missing bucket")
        if action not in expected or not (params.get("key") or "").startswith(expected[action]):
            issues.add("unexpected action or object prefix")
        if event.get("errorCode"):
            failed += 1
        else:
            successful.add(action)
print(f"Recorded role events {len(seen)}, including {failed} errors requiring review")
if issues:
    print("DRIFT", sorted(issues))
    sys.exit(2)
if successful != set(expected):
    print("INSUFFICIENT DATA for the expected read and write")
    sys.exit(3)
print("Expected policy and observed S3 scope agree within the logged window.")
