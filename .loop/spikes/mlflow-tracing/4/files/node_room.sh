#!/usr/bin/env bash
# Read-only: per Nomad node, unreserved memory and CPU (total minus node
# reservation minus running allocations), using the session's own tokens.
# Exit 0: at least one ready, eligible node fits MLflow at 768 MB / 500 MHz.
# Exit 1: no node fits. Exit 2: the token cannot read node totals, so the
# question is unanswered (per-node allocations are still printed).
set -euo pipefail
eval "$(localstack env)"
: "${NOMAD_ADDR:?NOMAD_ADDR not set by localstack env}"

api() { curl -sf -H "X-Nomad-Token: ${NOMAD_TOKEN:-}" "$NOMAD_ADDR$1"; }

echo "== allocated by running/pending allocs, per node (namespace read-job) =="
api '/v1/allocations?resources=true' | jq -r '
  [ .[] | select(.ClientStatus=="running" or .ClientStatus=="pending")
    | { node: .NodeName,
        mem: ([.AllocatedResources.Tasks // {} | .[] | .Memory.MemoryMB // 0] | add // 0),
        cpu: ([.AllocatedResources.Tasks // {} | .[] | .Cpu.CpuShares // 0] | add // 0) } ]
  | group_by(.node)[]
  | "\(.[0].node)\tallocs=\(length)\tmemAllocMB=\(map(.mem)|add)\tcpuAllocMHz=\(map(.cpu)|add)"' | column -t

echo "== node totals (node read) =="
code=$(curl -s -o /dev/null -w '%{http_code}' -H "X-Nomad-Token: ${NOMAD_TOKEN:-}" "$NOMAD_ADDR/v1/nodes")
if [ "$code" != 200 ]; then
  echo "GET /v1/nodes -> HTTP $code: session token lacks node read; totals unknown"
  exit 2
fi

NEED_MEM=768 NEED_CPU=500 TRIM_MEM=512
fit=0
for id in $(api /v1/nodes | jq -r '.[].ID'); do
  n=$(api "/v1/node/$id")
  name=$(jq -r .Name <<<"$n"); st=$(jq -r .Status <<<"$n"); el=$(jq -r .SchedulingEligibility <<<"$n")
  memT=$(jq '.NodeResources.Memory.MemoryMB // 0' <<<"$n"); cpuT=$(jq '.NodeResources.Cpu.CpuShares // 0' <<<"$n")
  memR=$(jq '.ReservedResources.Memory.MemoryMB // 0' <<<"$n"); cpuR=$(jq '.ReservedResources.Cpu.CpuShares // 0' <<<"$n")
  read -r memA cpuA < <(api "/v1/node/$id/allocations" | jq -r '
    [ .[] | select(.ClientStatus=="running" or .ClientStatus=="pending")
      | .AllocatedResources.Tasks // {} | .[] ] as $t
    | "\([$t[].Memory.MemoryMB // 0]|add // 0) \([$t[].Cpu.CpuShares // 0]|add // 0)"')
  memF=$((memT - memR - memA)); cpuF=$((cpuT - cpuR - cpuA)); f768=no; f512=no
  if [ "$st" = ready ] && [ "$el" = eligible ]; then
    [ $memF -ge $NEED_MEM ] && [ $cpuF -ge $NEED_CPU ] && { f768=yes; fit=1; }
    [ $memF -ge $TRIM_MEM ] && [ $cpuF -ge $NEED_CPU ] && f512=yes
  fi
  echo "$name $st/$el mem free=${memF}MB (tot $memT res $memR alloc $memA) cpu free=${cpuF}MHz (tot $cpuT res $cpuR alloc $cpuA) fit768=$f768 fit512=$f512"
done
[ $fit -eq 1 ] && echo "RESULT: a node fits 768 MB / 500 MHz" || { echo "RESULT: no node fits 768 MB / 500 MHz"; exit 1; }
