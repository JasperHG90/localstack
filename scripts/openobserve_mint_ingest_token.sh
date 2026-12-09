#!/usr/bin/env bash
# Mint an OpenObserve ingestion token and patch it into Vault KV for Alloy.
# Run by terraform_data.openobserve_alloy_token (deployments/applications/
# secrets.tf) on every apply.
#
# A named ingestion token (o2oi_...) may only ingest. It gets 401 on search,
# users, stream deletion and login (spike:openobserve-alloy-traces/3). Only an
# admin can create one, so this logs in as root.
#
# OpenObserve's port 5080 does not admit this machine, so the API calls go
# through an SSH tunnel to 127.0.0.1:5080 on the node, ending in a local unix
# socket (no local port to collide with).
#
# THE TRAPS:
# - Neither secret may reach a command line, where `ps` shows it. The root
#   login goes to curl as a config on stdin (`-K -`) and the token goes to
#   `vault kv patch ... token=-` on stdin. printf is a bash builtin, so it
#   starts no process. Never add `set -x`.
# - A repeated name gets 400, and there is no rotate and no delete (DELETE
#   gets 405). Create only when the name is absent, and rotate by passing a
#   new name, then disabling the old token.

set -euo pipefail

if [ "$#" -ne 6 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <token_kv_path> <token_name>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
token_path=$5
token_name=$6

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

# OpenObserve as root: curl reads the login from stdin, never from argv.
as_root() {
  printf 'user = "%s:%s"\n' "$email" "$password" |
    curl -K - --unix-socket "$sock" -fsS --max-time 30 "$@"
}

# Bounded like null_resource.bifrost_ready: two minutes, then fail the apply.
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

list_url=http://localhost/api/default/ingestion-tokens
find_token() {
  as_root "$list_url" | jq -r --arg name "$token_name" '.data[] | select(.name == $name) | .token'
}

token=$(find_token)
if [ -z "$token" ]; then
  echo "creating openobserve ingestion token '$token_name'" >&2
  as_root -X POST -H 'Content-Type: application/json' \
    --data "{\"name\":\"$token_name\"}" "$list_url" >/dev/null
  token=$(find_token)
fi

case $token in
  o2oi_*) ;;
  *)
    echo "openobserve returned no o2oi_ value for token '$token_name'" >&2
    exit 1
    ;;
esac

printf '%s' "$token" | vault kv patch -mount="$kv_mount" "$token_path" token=- >/dev/null
echo "patched openobserve ingestion token '$token_name' into $kv_mount/$token_path" >&2
