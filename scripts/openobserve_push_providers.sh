#!/usr/bin/env bash
# Register OpenObserve's model providers from git, so the files win over a UI
# edit or a wiped volume. Run by terraform_data.openobserve_providers
# (deployments/applications/services.tf) on every apply. The tunnel, the root
# login and the health wait work as in openobserve_push_alerts.sh.
#
# Each file in the folder is one provider without its endpoint or key: the
# script joins the forwarder address from its argument with the file's `path`,
# and adds the key from Vault. A file that names its availableModels keeps
# them, and they must be in Bifrost's catalog. A file that names none gets
# every other ollama/ model in the catalog, read on each run so the list
# cannot go stale. OpenObserve refuses a scorer on a model outside that list
# (spike:openobserve-ollama-models/2). It finds a
# provider by name, POSTs a missing one and PUTs an existing one by id. It PUTs
# on every run because OpenObserve masks the stored key, so a rotated key
# cannot be told from an unchanged one (spike:openobserve-model-provider/1).
#
# The root password and the Bifrost key may not reach a command line, where
# `ps` shows them. Never add `set -x`.

set -euo pipefail

if [ "$#" -ne 8 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <providers_dir> <forwarder_url> <key_kv_path> <bifrost_url>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
providers=$5
endpoint=$6
key_path=$7
bifrost=$8

email=$(vault kv get -mount="$kv_mount" -field=email "$root_path")
password=$(vault kv get -mount="$kv_mount" -field=password "$root_path")
api_key=$(vault kv get -mount="$kv_mount" -field=api_key "$key_path")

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

# Bifrost lists every catalog model of the key's providers, whatever models
# the key allows (spike:openobserve-ollama-models/1). The key goes to curl on
# stdin.
printf 'header = "Authorization: Bearer %s"\n' "$api_key" |
  curl -K - -fsS --max-time 30 "$bifrost/v1/models" >"$dir/catalog.json"
jq '[.data[].id | select(startswith("ollama/"))] | sort' "$dir/catalog.json" >"$dir/models.json"
if [ "$(jq length "$dir/models.json")" -eq 0 ]; then
  echo "bifrost's catalog at $bifrost lists no ollama/ models" >&2
  exit 1
fi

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
  missing=$(jq -r --slurpfile models "$dir/models.json" \
    '[.defaultModel, (.availableModels // [])[]] - $models[0] | join(" ")' "$file")
  if [ -n "$missing" ]; then
    echo "provider $(jq -r .name "$file"): $missing not in bifrost's catalog" >&2
    exit 1
  fi
done

# A model another file names belongs to that provider alone: clef answers only
# on Bifrost's decisions route, so the chat provider must not offer it.
jq -s '[.[].availableModels // [] | .[]]' "$providers"/*.json >"$dir/named.json"
jq --slurpfile named "$dir/named.json" '. - $named[0]' "$dir/models.json" >"$dir/rest.json"

url=http://localhost/api/default/providers
as_root "$url" >"$dir/stored.json"
for file in "$providers"/*.json; do
  name=$(jq -r .name "$file")
  # The key reaches jq through the environment, so it stays off argv.
  API_KEY=$api_key jq --arg e "$endpoint" --slurpfile models "$dir/rest.json" \
    'del(.path) + {availableModels: (.availableModels // $models[0]), endpoint: ($e + .path),
      authConfig: {api_key: env.API_KEY}}' \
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
