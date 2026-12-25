"""Print each spike alloc's status and its two tasks' states, from nomad job allocs -json on stdin."""
import json
import sys

t = sys.argv[1]
for a in sorted(json.load(sys.stdin), key=lambda a: a["TaskGroup"]):
    ts = a.get("TaskStates") or {}
    parts = []
    for n in ("main", "side"):
        x = ts.get(n) or {}
        parts.append(f"{n}={x.get('State')} restarts={x.get('Restarts')} failed={x.get('Failed')}")
    print(f"t={t}s group={a['TaskGroup']} alloc={a['ClientStatus']} " + " ".join(parts))
