#!/usr/bin/env bash
# Spike: can a task's workload identity, with a job_acl policy granting only
# read-job, list this node's allocations over the Task API socket, on podman
# 3.4.4 (jetson) and 4.9.3 (radxa)? Creates a throwaway policy and batch job,
# prints counts, then removes both.
set -u
cd "$(dirname "$0")"
NM=/tmp/claude-1000/s/982613833943/scratchpad/nm
$NM acl policy apply -namespace default -job spike-nomad-allocs -description "spike, removed after run" spike-nomad-allocs policy.hcl
$NM job run -detach job.nomad.hcl
for i in $(seq 1 40); do
  st=$($NM job allocs -json spike-nomad-allocs | python3 -c 'import json,sys; a=json.load(sys.stdin); print(" ".join(sorted(x["TaskGroup"]+"="+x["ClientStatus"] for x in a)))')
  case "$st" in *pending*|*running*|"") sleep 5;; *) break;; esac
done
echo "allocs: $st"
for a in $($NM job allocs -json spike-nomad-allocs | python3 -c 'import json,sys; [print(x["ID"]+":"+x["TaskGroup"]) for x in json.load(sys.stdin)]'); do
  id=${a%%:*}; g=${a##*:}
  echo "== $g stdout"; $NM alloc logs "$id" poll
  echo "== $g stderr"; $NM alloc logs -stderr "$id" poll | tail -5
done
$NM job stop -purge -yes spike-nomad-allocs >/dev/null
$NM acl policy delete spike-nomad-allocs
echo "cleanup: job $($NM job status spike-nomad-allocs >/dev/null 2>&1 && echo present || echo gone), policy $($NM acl policy info spike-nomad-allocs >/dev/null 2>&1 && echo present || echo gone)"
