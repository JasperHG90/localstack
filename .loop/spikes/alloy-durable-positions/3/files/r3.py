"""R3: did the 2026-12-09 Alloy replays that OOM-killed Loki lose lines? Per-minute Loki counts per host and source over 07:30-10:30 UTC (covers 09:15-09:19 whether UTC or CET); exit 0 iff no host that logs every minute has a zero minute."""
import json, subprocess, sys, urllib.parse
K = "/home/vscode/workspace/.ssh/id_rsa"
SSH = ["ssh", "-i", K, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "raspberry@192.168.2.47"]
def q(expr, start, end, step=60):
    qs = urllib.parse.urlencode({"query": expr, "start": start, "end": end, "step": step})
    out = subprocess.run(SSH + [f"curl -s 'localhost:3100/loki/api/v1/query_range?{qs}'"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["data"]["result"]
start, end = "2026-12-09T07:30:00Z", "2026-12-09T10:30:00Z"
nsteps = 181
bad = 0
for src, sel in [("journal", '{job="loki.source.journal.journal"}'), ("nomad", '{job=~"nomad.*"}')]:
    res = q(f"sum by (host) (count_over_time({sel}[1m]))", start, end)
    if not res:
        res = q(f"sum by (hostname) (count_over_time({sel}[1m]))", start, end)
    for r in res:
        host = next(iter(r["metric"].values()), "?")
        vals = {int(t): float(v) for t, v in r["values"]}
        present = len(vals)
        total = int(sum(vals.values()))
        zero = nsteps - present
        steady = present >= nsteps * 0.9
        print(f"{src:7} {host:18} minutes with lines {present}/{nsteps}  lines {total}  {'GAP' if steady and zero else ''}")
        if steady and zero:
            bad += 1
print("series checked; gaps in steady series:", bad)
sys.exit(1 if bad else 0)
