"""Offline control and negative cases. No AWS access required."""
import gzip
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

account = "000000000000"
arn = f"arn:aws:iam::{account}:"
bucket = "cloudguard-uploads-" + account
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "attached.json").write_text(json.dumps([
        arn + "policy/cloudguard-process-upload-s3-scoped",
        "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"]))
    (root / "inline.json").write_text("[]")
    for case, expected in [("control", 0), ("policy bucket", 2), ("event bucket", 2),
                           ("event prefix", 2), ("empty", 3)]:
        statements, events = [], []
        for action, prefix in [("GetObject", "incoming/"), ("PutObject", "metadata/incoming/")]:
            target = "different-bucket" if case == "policy bucket" else bucket
            statements.append(dict(Effect="Allow", Action="s3:" + action,
                                   Resource=f"arn:aws:s3:::{target}/{prefix}*"))
            events.append(dict(eventName=action, eventID=action, eventCategory="Data",
                               eventSource="s3.amazonaws.com", eventTime=datetime.now(timezone.utc).isoformat(),
                               userIdentity={"sessionContext": {"sessionIssuer": {
                                   "arn": arn + "role/cloudguard-process-upload-role"}}},
                               requestParameters=dict(bucketName="different-bucket" if case == "event bucket" else bucket,
                                                      key=("other/" if case == "event prefix" else prefix) + "test")))
        (root / "policy.json").write_text(json.dumps(dict(Statement=statements)))
        with gzip.open(root / "test.json.gz", "wt") as stream:
            json.dump(dict(Records=[] if case == "empty" else events), stream)
        result = subprocess.run([sys.executable, Path(__file__).with_name("compare-s3-scope.py"), tmp, account],
                                stdout=subprocess.PIPE, text=True)
        print(f"{case}: exit {result.returncode} | {result.stdout.strip().splitlines()[-1]}")
        if result.returncode != expected:
            raise SystemExit(1)
