"""Report locations and counts without printing credential material. Run from repo root."""
import re
import subprocess

def run(*args):
    return subprocess.check_output(args)

def scan(revision):
    hits = set()
    for item in run("git", "ls-tree", "-r", "--name-only", "-z", revision).split(b"\0"):
        if not item:
            continue
        content = run("git", "show", revision + ":" + item.decode())
        for line in content.splitlines():
            if re.search(rb"(?:AKIA|ASIA)[A-Z0-9]{16}", line):
                hits.add(item.decode())
            if re.search(rb"""(?i)(?:aws[_-]secret[_-]access[_-]key|secret_key)\s*[:=]\s*['"]?[a-z0-9+/]{40}""", line):
                hits.add(item.decode())
    return sorted(hits)

print("Revision", run("git", "rev-parse", "--short", "HEAD").decode().strip())
print("Current credential pattern paths", scan("HEAD"))
print("Historical change paths")
print(run("git", "log", "--all", "--format=%h", "--name-only", "-G",
          "(AKIA|ASIA)[A-Z0-9]{16}|[Ss][Ee][Cc][Rr][Ee][Tt][_][Kk][Ee][Yy].{1,6}[A-Za-z0-9+/]{40}").decode().strip())
for endpoint, field in [("actions/secrets","total_count"), ("actions/variables","total_count"),
                        ("environments","total_count")]:
    print(endpoint, run("gh","api","repos/lakunzy7/cloudguard/"+endpoint,"--jq","."+field).decode().strip())
