"""Read-only: can orangepi4a take mlflow at 1536 MB (+768 over today)?

Node total and reservation come from spike mlflow-tracing/5 (tot 3848, res 512,
so 3336 MB unreserved), because the session's deploy token cannot read nodes.
Current allocations come from /v1/allocations, which it can read.
Exit 0 if 3336 - allocated now >= 768, else 1.
"""

import json
import os
import re
import subprocess
import sys
import urllib.request

UNRESERVED_MB = 3848 - 512
EXTRA_MB = 1536 - 768
NODE = "orangepi4a"

env = subprocess.run(["localstack", "env"], capture_output=True, text=True, check=True).stdout
token = re.search(r"NOMAD_TOKEN=['\"]?([^'\"\s]+)", env).group(1)
addr = os.environ["NOMAD_ADDR"]
req = urllib.request.Request(
    f"{addr}/v1/allocations?resources=true", headers={"X-Nomad-Token": token}
)
allocs = json.load(urllib.request.urlopen(req, timeout=20))

total = 0
for a in allocs:
    if a["NodeName"] != NODE or a["ClientStatus"] not in ("running", "pending"):
        continue
    if a.get("DesiredStatus") != "run":
        continue
    tasks = (a.get("AllocatedResources") or {}).get("Tasks") or {}
    mem = sum((t.get("Memory") or {}).get("MemoryMB", 0) for t in tasks.values())
    total += mem
    print(f"{a['JobID']}/{a['TaskGroup']}\t{a['ClientStatus']}\t{a['NodeID'][:8]}\t{mem} MB")

free = UNRESERVED_MB - total
print(f"allocated now on {NODE}: {total} MB (was 1312 MB at mlflow-tracing/5)")
print(f"unreserved {UNRESERVED_MB} MB - allocated {total} MB = free {free} MB; need +{EXTRA_MB} MB")
print("RESULT:", "fits" if free >= EXTRA_MB else "does not fit")
sys.exit(0 if free >= EXTRA_MB else 1)
