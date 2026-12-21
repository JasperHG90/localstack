#!/usr/bin/env bash
# Register OpenObserve's model providers from git, so the files win over a UI
# edit or a wiped volume. Run by terraform_data.openobserve_providers
# (deployments/applications/services.tf) on every apply. The tunnel, the root
# login and the health wait work as in openobserve_push_alerts.sh.
#
# Each file in the folder is one provider without its endpoint or key: the
# script joins the proxy address from its argument with the file's `path`. The
# proxy is the openobserve job's llm-token-proxy sidecar, which adds the job's
# Vault token, so the key stored here is a placeholder. A file that names its
# availableModels keeps them, and they must be in the gateway's list. A file
# that names none gets every other ollama/ model in that list, read on each run
# so it cannot go stale. OpenObserve refuses a scorer on a model outside it
# (spike:openobserve-ollama-models/2). The script finds a provider by name,
# POSTs a missing one and PUTs an existing one by id.
#
# The root password may not reach a command line, where `ps` shows it. Never
# add `set -x`.

set -euo pipefail

if [ "$#" -ne 6 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <providers_dir> <proxy_url>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
providers=$5
endpoint=$6

email=$(vault kv get -mount="$kv_mount" -field=email "$root_path")
password=$(vault kv get -mount="$kv_mount" -field=password "$root_path")

dir=$(mktemp -d)
sock="$dir/openobserve.sock"
proxy="$dir/proxy.sock"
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
  -L "$sock:127.0.0.1:5080" -L "$proxy:${endpoint#http://}" "$ssh_target" >/dev/null 2>"$dir/ssh.err"; then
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

curl --unix-socket "$proxy" -fsS --max-time 30 http://localhost/v1/models >"$dir/catalog.json"
jq '[.data[].id]' "$dir/catalog.json" >"$dir/all.json"
jq 'map(select(startswith("ollama/"))) | sort' "$dir/all.json" >"$dir/models.json"
if [ "$(jq length "$dir/models.json")" -eq 0 ]; then
  echo "agentgateway lists no ollama/ models through $endpoint" >&2
  exit 1
fi

# Every file's models are checked before the first write, so a bad file
# leaves OpenObserve as it was.
for file in "$providers"/*.json; do
  if ! jq -e '(.path | type == "string" and startswith("/"))
      and (.defaultModel | type == "string" and . != "")
      and ((has("availableModels") | not) or (.availableModels | type == "array" and length > 0))' \
    "$file" >/dev/null; then
    echo "$file: needs a path starting with /, a defaultModel, and no empty availableModels" >&2
    exit 1
  fi
  missing=$(jq -r --slurpfile models "$dir/all.json" \
    '[.defaultModel, (.availableModels // [])[]] - $models[0] | join(" ")' "$file")
  if [ -n "$missing" ]; then
    echo "provider $(jq -r .name "$file"): $missing not in agentgateway's model list" >&2
    exit 1
  fi
done

# A model another file names belongs to that provider alone: a decision model
# answers only on the decisions route, so the chat provider must not offer it.
jq -s '[.[].availableModels // [] | .[]]' "$providers"/*.json >"$dir/named.json"
jq --slurpfile named "$dir/named.json" '. - $named[0]' "$dir/models.json" >"$dir/rest.json"

url=http://localhost/api/default/providers
as_root "$url" >"$dir/stored.json"
for file in "$providers"/*.json; do
  name=$(jq -r .name "$file")
  jq --arg e "$endpoint" --slurpfile models "$dir/rest.json" \
    'del(.path) + {availableModels: (.availableModels // $models[0]), endpoint: ($e + .path),
      authConfig: {api_key: "unused-the-sidecar-supplies-the-token"}}' \
    "$file" >"$dir/body.json"
  id=$(jq -r --arg n "$name" '[.list[] | select(.name == $n)][0].id // empty' "$dir/stored.json")
  if [ -z "$id" ]; then
    echo "creating provider $name" >&2
    as_root -X POST --data @"$dir/body.json" "$url" >/dev/null
  else
    echo "updating provider $name" >&2
    as_root -X PUT --data @"$dir/body.json" "$url/$id" >/dev/null
  fi
done
