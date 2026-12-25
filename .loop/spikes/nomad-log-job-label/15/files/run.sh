#!/usr/bin/env bash
# Spike: with a poststart sidecar whose image never pulls and a task-level
# restart { mode = "delay" }, does the main task start and keep running, and
# does the allocation stay running past the restart interval instead of
# failing? Runs a throwaway service job on jetson-orin-nano for about 150 s,
# then purges it.
set -u
cd "$(dirname "$0")"
NM=/tmp/claude-1000/s/982613833943/scratchpad/nm
$NM job run -detach job.nomad.hcl >/dev/null
rc=1
for t in 30 90 150; do
  sleep $(( t == 30 ? 30 : 60 ))
  $NM job allocs -json spike-sidecar-restart | python3 -c '
import json, sys
t = sys.argv[1]
for a in json.load(sys.stdin):
    ts = a.get("TaskStates") or {}
    def s(n):
        x = ts.get(n) or {}
        return f"{x.get(\"State\")} restarts={x.get(\"Restarts\")} failed={x.get(\"Failed\")}"
    print(f"t={t}s alloc={a[\"ClientStatus\"]} main=[{s(\"main\")}] side=[{s(\"side\")}]")' "$t"
done
final=$($NM job allocs -json spike-sidecar-restart | python3 -c '
import json, sys
a = json.load(sys.stdin)
ok = len(a) == 1 and a[0]["ClientStatus"] == "running" and a[0]["TaskStates"]["main"]["State"] == "running" and a[0]["TaskStates"]["side"]["Restarts"] >= 2
print("PASS" if ok else "FAIL")')
echo "result: $final (alloc running, main running, sidecar restarted at least twice, past its 1m interval)"
echo "== sidecar events (last 6)"
$NM alloc status -json "$($NM job allocs -json spike-sidecar-restart | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["ID"])')" | python3 -c '
import json, sys
for e in json.load(sys.stdin)["TaskStates"]["side"]["Events"][-6:]:
    print(" ", e["Type"], "|", (e.get("DisplayMessage") or "")[:140])'
$NM job stop -purge -yes spike-sidecar-restart >/dev/null
echo "cleanup: job $($NM job status spike-sidecar-restart >/dev/null 2>&1 && echo present || echo gone)"
[ "$final" = PASS ]
