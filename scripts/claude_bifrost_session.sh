#!/usr/bin/env bash
# Run Claude Code with a fresh session id Bifrost copies onto its chat spans,
# so OpenObserve's Sessions view groups the launch under its agent. Install it
# on PATH ahead of the real `claude`, as `claude` (a symlink works).
#
# Claude Code sends its own session id only in x-claude-code-session-id, which
# Bifrost keeps on the root span. Bifrost skips gen_ai.* and session.* dims on
# child spans, so the id goes out under the traceloop name OpenObserve reads.
# The id is per launch: a resumed session gets a new one.

set -euo pipefail

header=x-bf-dim-traceloop.association.properties.session_id

real=
IFS=: read -r -a dirs <<<"$PATH"
for d in "${dirs[@]}"; do
  candidate="${d:-.}/claude"
  if [ -x "$candidate" ] && [ ! -d "$candidate" ] && ! [ "$candidate" -ef "$0" ]; then
    real=$candidate
    break
  fi
done
if [ -z "$real" ]; then
  echo "$0: no claude on PATH besides this wrapper" >&2
  exit 127
fi

if command -v uuidgen >/dev/null; then
  session=$(uuidgen | tr '[:upper:]' '[:lower:]')
else
  session=$(cat /proc/sys/kernel/random/uuid)
fi

# A nested launch inherits the parent's line, so drop it before adding ours.
kept=$(printf '%s\n' "${ANTHROPIC_CUSTOM_HEADERS:-}" | grep -v "^$header:" || true)
ANTHROPIC_CUSTOM_HEADERS="${kept:+$kept
}$header: $session"
export ANTHROPIC_CUSTOM_HEADERS

exec "$real" "$@"
