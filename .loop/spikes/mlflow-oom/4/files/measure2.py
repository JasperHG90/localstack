"""Boot mlflow server 3.18.0 (production image) and measure memory.

(c) executor job engine, periodic tasks off, judge workers 1, then submit one
invoke_scorer job with a bogus scorer and sample memory while it runs.
(d) job execution off. Exits 0 when (c) boots under 1000 MB PSS, its log has
no job runner error, and the runner claims the job.
"""

import subprocess
import sys
import time

IMAGE = "ghcr.io/jasperhg90/mlflow:v3.18.0-2"
NAME = "mlflow-oom-spike"
SETTLE_S = 75
CAP_MB = 1536

PROBE = r"""
for p in /proc/[0-9]*; do
  c=$(tr '\0\n' '  ' < $p/cmdline 2>/dev/null | cut -c1-110)
  case "$c" in */proc/*) continue;; *python*) ;; *) continue;; esac
  r=$(awk '/VmRSS/{print $2}' $p/status)
  s=$(awk '/^Pss:/{print $2}' $p/smaps_rollup 2>/dev/null)
  echo "${p#/proc/}|$r|$s|$c"
done
"""


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def sh_all(*args):
    p = subprocess.run(args, capture_output=True, text=True)
    return p.stdout + p.stderr


JOB = r"""
import json, os, time, urllib.request
base = {int(p) for p in os.listdir("/proc") if p.isdigit()}
req = urllib.request.Request(
    "http://127.0.0.1:5050/ajax-api/3.0/jobs/",
    data=json.dumps({"job_name": "invoke_scorer", "params": {"experiment_id": "0",
        "serialized_scorer": "{\"bogus\": 1}", "trace_ids": ["tr-0"]}}).encode(),
    headers={"Content-Type": "application/json"}, method="POST")
job = json.load(urllib.request.urlopen(req))
print("  job submitted:", job["job_id"], job["status"])
peak, seen, status = 0, set(), None
for _ in range(120):
    for p in os.listdir("/proc"):
        if not p.isdigit() or int(p) in base or int(p) == os.getpid():
            continue
        try:
            cmd = open(f"/proc/{p}/cmdline").read().replace("\0", " ")[:120]
            pss = next(int(l.split()[1]) for l in open(f"/proc/{p}/smaps_rollup") if l.startswith("Pss:"))
        except Exception:
            continue
        if "python" in cmd:
            seen.add(cmd)
            peak = max(peak, pss // 1024)
    j = json.load(urllib.request.urlopen(f"http://127.0.0.1:5050/ajax-api/3.0/jobs/{job['job_id']}"))
    status = j["status"]
    if status not in ("PENDING", "RUNNING"):
        break
    time.sleep(0.25)
print("  job final status:", status, "error:", str(j.get("error_message"))[:200])
print("  new python procs during job:", sorted(seen))
print("  peak PSS of new job process(es):", peak, "MB")
"""


def submit_job():
    return sh_all("docker", "exec", NAME, "python3", "-c", JOB)


def run(label, env, job=False):
    sh("docker", "rm", "-f", NAME)
    cmd = ["docker", "run", "-d", "--name", NAME, "--memory", "2500m"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [IMAGE, "mlflow", "server", "--host", "0.0.0.0", "--port", "5050",
            "--workers", "1", "--backend-store-uri", "sqlite:////tmp/m.db"]
    subprocess.run(cmd, check=True, capture_output=True)
    time.sleep(SETTLE_S)
    usage = sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", NAME).strip()
    rows = []
    for line in sh("docker", "exec", NAME, "sh", "-c", PROBE).splitlines():
        pid, rss, pss, c = line.split("|", 3)
        rows.append((int(pid), int(rss) // 1024, int(pss or 0) // 1024, c))
    log = sh_all("docker", "logs", NAME)
    job_out = submit_job() if job else ""
    sh("docker", "rm", "-f", NAME)
    print(f"== ({label}) env={env} container={usage}")
    for pid, rss, pss, c in sorted(rows):
        print(f"  pid={pid:<4} rss={rss:>4}MB pss={pss:>4}MB  {c}")
    jobs = [r for r in rows if "jobs" in r[3]]
    tot_pss = sum(r[2] for r in rows)
    job_pss = sum(r[2] for r in jobs)
    print(f"  python procs={len(rows)} job-runner procs={len(jobs)} "
          f"total pss={tot_pss}MB job-runner pss={job_pss}MB "
          f"({100 * job_pss // max(tot_pss, 1)}%) total rss={sum(r[1] for r in rows)}MB")
    for line in log.splitlines():
        if any(w in line.lower() for w in ("job", "executor", "error", "traceback", "huey")):
            print("  log:", line[:220])
    if job_out:
        print(job_out)
    return tot_pss, log, job_out



c_tot, c_log, c_job = run("c", {"MLFLOW_SERVER_JOB_EXECUTION_ENGINE": "executor",
                                "MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS": "false",
                                "MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS": "1"}, job=True)
run("d", {"MLFLOW_SERVER_ENABLE_JOB_EXECUTION": "false"})
log_ok = "traceback" not in c_log.lower() and " error" not in c_log.lower()
claimed = "final status: PENDING" not in c_job and "job submitted" in c_job
print(f"(c) under 1000 MB: {c_tot < 1000}; log clean: {log_ok}; job claimed: {claimed}")
sys.exit(0 if c_tot < 1000 and log_ok and claimed else 1)
