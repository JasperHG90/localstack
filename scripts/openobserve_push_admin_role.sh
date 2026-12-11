#!/usr/bin/env bash
# Keep a custom OpenObserve role that may do everything, for a Vault group to
# map onto. Run by terraform_data.openobserve_admin_role
# (deployments/applications/services.tf) on every apply. The tunnel, the root
# login and the health wait work as in openobserve_push_alerts.sh.
#
# With O2_MAP_GROUP_TO_ROLE on, a Vault group reaches only a custom role of the
# same name: group `admin` never reaches the built-in admin, a custom role may
# not be named `admin`, and root cannot promote an SSO user
# (spike:openobserve-enterprise/10). So the role gets AllowAll on every
# resource type the API lists. Granting a set it already holds answers 200
# (spike:openobserve-dex-signin/1), so the grant runs every time and picks up a
# resource type a new OpenObserve release adds.
#
# The root password may not reach a command line, where `ps` shows it. Never
# add `set -x`.

set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <role>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
role=$5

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
if ! as_root "$url/roles" | jq -e --arg r "$role" 'index($r) != null' >/dev/null; then
  echo "creating role $role" >&2
  jq -n --arg r "$role" '{role: $r}' >"$dir/role.json"
  as_root -X POST --data @"$dir/role.json" "$url/roles" >/dev/null
fi

as_root "$url/resources" >"$dir/resources.json"
jq '{add: ([.[].key] | unique | map({object: "\(.):_all_default", permission: "AllowAll"})),
  remove: [], add_users: [], remove_users: []}' "$dir/resources.json" >"$dir/grant.json"
if [ "$(jq '.add | length' "$dir/grant.json")" -eq 0 ]; then
  echo "openobserve listed no resource types" >&2
  exit 1
fi
echo "granting $role AllowAll on $(jq '.add | length' "$dir/grant.json") resource types" >&2
as_root -X PUT --data @"$dir/grant.json" "$url/roles/$role" >/dev/null
