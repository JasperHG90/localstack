#!/usr/bin/env bash
# Give a job its own OpenObserve login. Run by the terraform_data.openobserve_*_login
# resources (deployments/applications/secrets.tf) on every apply. The tunnel,
# the root login and the health wait work as in openobserve_push_alerts.sh.
#
# The login is a service account in a custom role that holds the grants given
# as <object>=<permission>. An object `dataset:@<name>`, `provider:@<name>` or
# `pfolder:@<name>` (a folder of saved prompts) is looked up by name.
# Granting what the role holds answers 200, so the grant runs every time and
# follows a dataset that was made again. A grant dropped from the arguments
# stays on the role: remove it in the UI. Any login may write rows to any log
# stream, with or without a grant (v1.2.0).
#
# OpenObserve shows a service account's token only when it makes or rotates
# it, so the script rotates whenever Vault holds `unset` and otherwise leaves the
# token alone. It writes `unset` before it makes a missing account, so a run
# that fails halfway is put right by the next one.
#
# No secret may reach a command line, where `ps` shows it. Never add `set -x`.

set -euo pipefail

if [ "$#" -lt 8 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <login_kv_path> <account_email> <role> <object=permission>..." >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
login_path=$5
account=$6
role=$7
shift 7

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

url=http://localhost/api/default
grants=()
for grant in "$@"; do
  if [[ "$grant" == *:@* ]]; then
    kind=${grant%%:@*}
    name=${grant#*:@}
    name=${name%=*}
    case "$kind" in
      dataset) list="$url/datasets" what=dataset ;;
      provider) list="$url/providers" what=provider ;;
      pfolder) list=http://localhost/api/v2/default/folders/prompts what="prompt folder" ;;
      *) echo "cannot look up a $kind by name: $grant" >&2; exit 64 ;;
    esac
    id=$(as_root "$list" | jq -r --arg n "$name" '[.list[] | select(.name == $n)][0] | .id // .folderId // empty')
    if [ -z "$id" ]; then
      echo "openobserve has no $what $name" >&2
      exit 1
    fi
    grant="$kind:$id=${grant##*=}"
  fi
  grants+=("$grant")
done

stored=$(vault kv get -mount="$kv_mount" -field=token "$login_path")
as_root "$url/service_accounts" >"$dir/accounts.json"
if ! jq -e --arg u "$account" 'any(.data[]; .email == $u)' "$dir/accounts.json" >/dev/null; then
  echo "creating service account $account" >&2
  vault kv patch -mount="$kv_mount" "$login_path" token=unset >/dev/null
  stored=unset
  jq -n --arg u "$account" '{email: $u, first_name: ($u | split("@")[0]), last_name: "job"}' >"$dir/account.json"
  as_root -X POST --data @"$dir/account.json" "$url/service_accounts" >/dev/null
fi

as_root "$url/roles" >"$dir/roles.json"
if ! jq -e --arg r "$role" 'index($r) != null' "$dir/roles.json" >/dev/null; then
  echo "creating role $role" >&2
  jq -n --arg r "$role" '{role: $r}' >"$dir/role.json"
  as_root -X POST --data @"$dir/role.json" "$url/roles" >/dev/null
fi
jq -n --arg u "$account" '{
    add: [$ARGS.positional[] | split("=") | {object: .[0], permission: .[1]}],
    remove: [], add_users: [$u], remove_users: []
  }' --args "${grants[@]}" >"$dir/grant.json"
as_root -X PUT --data @"$dir/grant.json" "$url/roles/$role" >/dev/null

if [ "$stored" = unset ]; then
  echo "rotating the token of $account" >&2
  token=$(as_root -X PUT --data '{}' "$url/service_accounts/$account?rotateToken=true" | jq -r '.token // empty')
  if [ -z "$token" ]; then
    echo "openobserve returned no token for $account" >&2
    exit 1
  fi
  printf '%s' "$token" | vault kv patch -mount="$kv_mount" "$login_path" user="$account" token=- >/dev/null
  echo "patched the login of $account into $kv_mount/$login_path" >&2
fi
