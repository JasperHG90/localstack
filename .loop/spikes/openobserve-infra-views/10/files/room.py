"""Unallocated Nomad memory per node, from live Prometheus; exit 0 iff every node has >= 128 MB."""
import json, subprocess, sys
cmd = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
       "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "raspberry@192.168.2.47",
       "curl -s -G localhost:9090/api/v1/query --data-urlencode 'query=nomad_client_unallocated_memory'"]
res = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)["data"]["result"]
rows = sorted((r["metric"].get("node", r["metric"].get("instance")), float(r["value"][1])) for r in res)
for node, mb in rows:
    print(f"{node}: {mb:.0f} MB unallocated")
print("nodes:", len(rows))
sys.exit(0 if len(rows) == 5 and all(mb >= 128 for _, mb in rows) else 1)
