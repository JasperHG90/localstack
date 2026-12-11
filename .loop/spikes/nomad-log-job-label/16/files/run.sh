#!/usr/bin/env bash
# Spike: a poststart sidecar with a task-level restart { mode = "delay" }, in
# two groups on jetson-orin-nano. In "pull" its image never pulls; in "crash"
# it pulls and exits 1. Does the main task keep running, and does the alloc
# stay running past the restart interval? Runs a throwaway service job about
# 150 s, then purges it. Exit 0 only if "crash" stays running; "pull" is
# reported, not required.
set -u
cd "$(dirname "$0")"
NM=/tmp/claude-1000/s/982613833943/scratchpad/nm
$NM job run -detach job.nomad.hcl >/dev/null
for t in 30 90 150; do
  sleep $(( t == 30 ? 30 : 60 ))
  $NM job allocs -json spike-sidecar-restart | python3 report.py "$t"
done
for g in pull crash; do
  id=$($NM job allocs -json spike-sidecar-restart | python3 -c "import json,sys; print([a['ID'] for a in json.load(sys.stdin) if a['TaskGroup']=='$g'][0])")
  echo "== $g: main events (last 3), side events (last 5)"
  $NM alloc status -json "$id" | python3 -c '
import json, sys
st = json.load(sys.stdin)["TaskStates"]
for n, k in (("main", 3), ("side", 5)):
    for e in st[n]["Events"][-k:]:
        print(" ", n, e["Type"], "|", (e.get("DisplayMessage") or "")[:110])'
done
crash_ok=$($NM job allocs -json spike-sidecar-restart | python3 -c '
import json, sys
a = [x for x in json.load(sys.stdin) if x["TaskGroup"] == "crash"]
ok = len(a) == 1 and a[0]["ClientStatus"] == "running" and a[0]["TaskStates"]["main"]["State"] == "running" and a[0]["TaskStates"]["side"]["Restarts"] >= 2
print("PASS" if ok else "FAIL")')
echo "crash group: $crash_ok (alloc running, main running, sidecar restarted at least twice, past its 1m interval)"
$NM job stop -purge -yes spike-sidecar-restart >/dev/null
echo "cleanup: job $($NM job status spike-sidecar-restart >/dev/null 2>&1 && echo present || echo gone)"
[ "$crash_ok" = PASS ]
