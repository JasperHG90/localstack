#!/usr/bin/env bash
# Push OpenObserve's gen_ai agent mapping from git, so the file wins over a UI
# edit or a wiped volume. Run by terraform_data.openobserve_genai_settings
# (deployments/applications/services.tf) on every apply. The tunnel, the root
# login and the health wait work as in openobserve_push_alerts.sh.
#
# The mapping names the span fields OpenObserve reads an agent from at ingest
# (spike:llm-traces-sessions-agents/4). A PUT replaces all four keys, so the
# file holds all four; an empty list replaces OpenObserve's default for that
# key. The script PUTs only when the stored mapping differs from the file.
#
# The root password may not reach a command line, where `ps` shows it. Never
# add `set -x`.

set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <agent_mapping_json>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
mapping=$5

email=$(vault kv get -mount="$kv_mount" -field=email "$root_path")
password=$(vault kv get -mount="$kv_mount" -field=password "$root_path")

dir=$(mktemp -d)
sock="$dir/openobserve.sock"
control="$dir/ssh.control"
ssh_opts=(-i "$ssh_key" -o BatchMode=yes -o ConnectTimeout=10
  -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
  -S "$control")

close_tunnel() {
  ssh "${ssh_opts[@]}" -O exit "$ssh_target" 2>/dev/null || true
  rm -rf "$dir"
}
trap close_tunnel EXIT

# The backgrounded master must not hold Terraform's output pipes open, or
# local-exec waits on it.
if ! ssh "${ssh_opts[@]}" -M -f -N -o ExitOnForwardFailure=yes \
  -L "$sock:127.0.0.1:5080" "$ssh_target" >/dev/null 2>"$dir/ssh.err"; then
  cat "$dir/ssh.err" >&2
  exit 1
fi

# OpenObserve as root: curl reads the login from stdin, never from argv, so a
# request body goes in as a file.
as_root() {
  printf 'user = "%s:%s"\n' "$email" "$password" |
    curl -K - --unix-socket "$sock" -fsS --max-time 30 -H 'Content-Type: application/json' "$@"
}

ready=
for _ in $(seq 1 60); do
  if curl --unix-socket "$sock" -fsS --max-time 5 -o /dev/null http://localhost/healthz 2>/dev/null; then
    ready=1
    break
  fi
  echo "waiting for openobserve /healthz..." >&2
  sleep 2
done
if [ -z "$ready" ]; then
  echo "openobserve did not become ready" >&2
  exit 1
fi

url=http://localhost/api/default/settings/gen_ai/agent_mapping
as_root "$url" >"$dir/stored.json"
if jq -e --slurpfile f "$mapping" '. == $f[0]' "$dir/stored.json" >/dev/null; then
  echo "gen_ai agent mapping is up to date" >&2
  exit 0
fi
echo "updating gen_ai agent mapping" >&2
as_root -X PUT --data @"$mapping" "$url" >/dev/null
