"""Boot mlflow server 3.18.0 (production image) twice and measure memory.

(a) defaults, (b) MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS=1 +
MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS=false. Exits 0 only when the job
runner's processes hold most of the boot memory in (a) and (b) stays under
1536 MB, i.e. when risk R2 does not hold.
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


def run(label, env):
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
    return tot_pss, job_pss


a_tot, a_job = run("a", {})
b_tot, _ = run("b", {"MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS": "1",
                     "MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS": "false"})
ok = a_job * 2 > a_tot and b_tot < CAP_MB
print(f"job runner majority in (a): {a_job * 2 > a_tot}; (b) under {CAP_MB} MB: {b_tot < CAP_MB}")
sys.exit(0 if ok else 1)
