#!/usr/bin/env bash
# Spike: what keeps OpenViking v0.5.6 enqueuing Semantic jobs with no new
# input, why jobs requeue, and is there a config switch for either?
#
# Copies the openviking and openviking_cli packages out of the base image
# (no container is started, no live API is called), prints the code sites,
# and checks four claims. Exits 0 only when ov.conf has a switch that turns
# off upward re-summarisation (the risk does not hold); exits 1 otherwise.
set -uo pipefail

IMAGE=${IMAGE:-ghcr.io/volcengine/openviking:v0.5.6}
OUT=${OUT:-/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov1/pkg}
SP=/app/.venv/lib/python3.13/site-packages

if [ ! -d "$OUT/openviking" ] || [ ! -d "$OUT/openviking_cli" ]; then
  mkdir -p "$OUT"
  cid=$(docker create --platform linux/arm64 "$IMAGE") || exit 2
  docker cp "$cid:$SP/openviking" "$OUT/" >/dev/null || exit 2
  docker cp "$cid:$SP/openviking_cli" "$OUT/" >/dev/null || exit 2
  docker rm "$cid" >/dev/null
fi
cd "$OUT" || exit 2
grep -q '0.5.6' openviking/_version.py || { echo "not v0.5.6"; exit 2; }

P=openviking/storage/queuefs/semantic_processor.py
E=openviking/storage/queuefs/semantic_executor.py
A=openviking/storage/abstract_overview.py
F=openviking/storage/queuefs/semantic_ops/freshness_policy.py
C=openviking_cli/utils/config/parser_config.py

show() { echo; echo "== $1"; sed -n "$2p" "$3" | nl -ba -v "${2%%,*}"; }

echo "### 1. Who enqueues Semantic work"
grep -rn --include=*.py 'SemanticMsg(' openviking | grep -v 'semantic_msg.py' | grep -v __pycache__
show "parent refresh: one non-recursive msg for the parent only" 400,409 "$P"
show "gate: plan_abstract_overview_refresh, lock_timeout 1.0" 427,443 "$P"
show "enqueue of the parent msg" 464,483 "$P"
show "called after every non-stale directory job" 848,860 "$P"
show "stop set: climbs to viking://user/<id>" 421,426 "$P"
show "freshness: missing baseline or <=overview_sample_limit entries => refresh now" 46,61 "$F"
show "l0_body_changed = sha256 of regenerated abstract != old (any LLM wording change)" 627,632 "$A"
show "SemanticMsg defaults: aggregate_directory/propagate_to_parent True" 76,79 openviking/storage/queuefs/semantic_msg.py
echo; echo "== post-write hooks (does writing .overview.md/.abstract.md enqueue anything?)"
grep -rn --include=*.py 'set_post_write_hook(' openviking | grep -v 'def set_post_write_hook'

echo; echo "### 2. Requeues"
show "lock error => whole message re-enqueued" 882,898 "$P"
show "circuit breaker open => re-enqueue" 615,626 "$P"
show "sidecar write takes exact locks itself when the job holds none" 576,582 "$A"
grep -n 'timeout_secs: float = 0.0' openviking/pyagfs/async_client.py | head -1
show "dispatch reads pending snapshot under lock (raises LockAcquisitionError)" 690,718 "$E"
show "overview VLM call precedes the write" 1687,1714 "$E"
show "write failure swallowed in executor (logged at debug), VLM work lost" 1728,1739 "$E"
show "SemanticLockScope: parent_refresh carries no handoff => lock None" 36,70 openviking/storage/queuefs/semantic_lock.py
show "VLM retries per logical call (vlm.max_retries default 3)" 171,171 openviking_cli/utils/config/vlm_config.py

echo; echo "### 2b. What the observer's Semantic Total counts"
show "Total = pending + processing + processed" 45,46 openviking/storage/observers/queue_observer.py
show "processed/requeued are in-memory counters since process start; a requeue counts as processed and adds a new pending" 119,128 openviking/storage/queuefs/named_queue.py

echo; echo "### 3. Config keys"
show "SemanticConfig (ov.conf 'semantic')" 688,725 "$C"

echo; echo "### Checks"
fail=0
hooks=$(grep -rln --include=*.py 'set_post_write_hook(' openviking | grep -v 'viking_fs/__init__.py')
[ "$hooks" = "openviking/ttl/wiring.py" ] \
  && echo "OK   write_file post-write hook is wired only to TTL: no write->semantic self-trigger" \
  || { echo "FAIL post-write hook callers: $hooks"; fail=1; }

n=$(grep -c 'SemanticMsg(' "$P")
grep -A12 'parent_msg = SemanticMsg(' "$P" | grep -q 'recursive=False' && [ "$n" = 1 ] \
  && echo "OK   the processor's only producer enqueues one non-recursive parent per finished job (no branching, no downward fan-out)" \
  || { echo "FAIL processor producers: $n"; fail=1; }

keys=$(sed -n '/^class SemanticConfig/,/def __post_init__/p' "$C" | grep -oE '^    [a-z_]+:' | tr -d ' :' | tr '\n' ' ')
echo "INFO SemanticConfig keys: $keys"
if echo "$keys" | grep -qiE 'propagat|recurs|auto|disable|enable|lock'; then
  echo "SWITCH config key found that may stop propagation"; switch=1
else
  echo "NONE no ov.conf key disables parent propagation or changes semantic lock timeouts"; switch=0
fi
grep -q 'lock_timeout_secs=1.0' "$P" && echo "INFO parent-refresh lock timeout is hard-coded 1.0 s"

[ $fail = 0 ] || exit 3
[ $switch = 1 ] && exit 0
exit 1
