"""R3: do nomad_client_allocations_* lack a job label, and can running allocations be counted per job from per-allocation metrics?

Queries live Prometheus on ubuntu over SSH. Prints counts only. Exit 0 iff the
per-node gauges carry no exported_job and the per-job count returns jobs.
"""
import json, subprocess, sys, urllib.parse
def q(expr):
    out = subprocess.run(["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                          "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "raspberry@192.168.2.47",
                          f"curl -s 'localhost:9090/api/v1/query?query={urllib.parse.quote(expr)}'"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["data"]["result"]
gauges = q("nomad_client_allocations_running")
labels = sorted({k for x in gauges for k in x["metric"]})
print("nomad_client_allocations_running series:", len(gauges), "labels:", labels)
per_job = q("count by (exported_job) (count by (exported_job, alloc_id) (nomad_client_allocs_memory_rss))")
print("jobs with a running-allocation count:", len(per_job), "total allocations:", sum(int(x["value"][1]) for x in per_job))
rss = q("nomad_client_allocs_memory_rss")
print("per-allocation labels:", sorted({k for x in rss for k in x["metric"]}))
ok = gauges and "exported_job" not in labels and len(per_job) > 0
print("R3 settled by per-allocation count" if ok else "R3 holds")
sys.exit(0 if ok else 1)
