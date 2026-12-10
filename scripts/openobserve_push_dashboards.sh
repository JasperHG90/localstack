#!/usr/bin/env bash
# Push every dashboard JSON file in a folder to OpenObserve, so the file in git
# wins. Run by terraform_data.openobserve_dashboards (deployments/applications/
# services.tf) on every apply, because OpenObserve keeps dashboards in its own
# database: an edit in the UI or a wiped volume changes nothing Terraform sees.
#
# The tunnel, the root login and the health wait work as in
# openobserve_mint_ingest_token.sh.
#
# THE TRAPS (OpenObserve v1.2.0, spike:tempo-to-openobserve/4):
# - POST ignores any dashboardId in the body and mints its own, and titles need
#   not be unique, so a second POST makes a duplicate. Find the dashboard by
#   exact title (the list's ?title= is a substring match), then PUT.
# - PUT needs ?hash=<current hash>: none gets 500, a stale one 409.
# - Every PUT changes the hash, even with the same body. Compare what the file
#   sets with what is stored and PUT only when they differ, or every apply
#   rewrites every dashboard.
# - The root password may not reach a command line, where `ps` shows it. Never
#   add `set -x`.
#
# A file may hold __BIFROST_UNMONITORED_KEYS__, which the script replaces with
# $BIFROST_UNMONITORED_KEYS before comparing, so the key names stay out of git.
# The value comes from git-ignored tfvars and, like the password, never reaches
# a command line: bash's own substitution and printf do the work.

set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <dashboards_dir>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
dashboards_dir=$5

# Folder names are unique per org, so the name finds it again.
folder=lab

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

folders_url=http://localhost/api/v2/default/folders/dashboards
find_folder() {
  as_root "$folders_url" | jq -r --arg name "$folder" '.list[] | select(.name == $name) | .folderId'
}
folder_id=$(find_folder)
if [ -z "$folder_id" ]; then
  echo "creating openobserve dashboard folder '$folder'" >&2
  jq -n --arg name "$folder" '{name: $name, description: "Dashboards pushed from git"}' >"$dir/folder.json"
  as_root -X POST --data @"$dir/folder.json" "$folders_url" >/dev/null
  folder_id=$(find_folder)
fi

dashboards_url=http://localhost/api/default/dashboards

# True when every value the file sets, and the length of every list in it,
# matches what OpenObserve stores. The server fills in its own fields (the id,
# owner, created) and adds some the file never names, so those are left out.
# shellcheck disable=SC2016
same='
  def leaves: [paths((type != "object" and type != "array") or length == 0)];
  def lists: [paths(type == "array")];
  ($file | del(.dashboardId, .owner, .created, .role)) as $f
  | ($f | leaves | all(. as $p | ($f | getpath($p)) == ($stored | getpath($p))))
    and ($f | lists | all(. as $p | ($f | getpath($p) | length) == ($stored | getpath($p) | length)))
'

placeholder=__BIFROST_UNMONITORED_KEYS__
file="$dir/dashboard.json"

shopt -s nullglob
for source in "$dashboards_dir"/*.json; do
  body=$(<"$source")
  if [[ $body == *"$placeholder"* ]]; then
    if [ -z "${BIFROST_UNMONITORED_KEYS:-}" ]; then
      echo "$source holds $placeholder but BIFROST_UNMONITORED_KEYS is not set" >&2
      exit 1
    fi
    body=${body//"$placeholder"/"$BIFROST_UNMONITORED_KEYS"}
  fi
  printf '%s\n' "$body" >"$file"
  title=$(jq -er '.title' "$file")
  ids=$(as_root "$dashboards_url?folder=$folder_id" |
    jq -r --arg title "$title" '.dashboards[] | select(.title == $title) | .dashboard_id')
  count=$(grep -c . <<<"$ids" || true)

  case $count in
    0)
      echo "creating dashboard '$title'" >&2
      as_root -X POST --data @"$file" "$dashboards_url?folder=$folder_id" >/dev/null
      ;;
    1)
      as_root "$dashboards_url/$ids?folder=$folder_id" >"$dir/stored.json"
      if jq -e --slurpfile file "$file" '.v8 as $stored | $file[0] as $file | '"$same" \
        "$dir/stored.json" >/dev/null; then
        echo "dashboard '$title' is up to date" >&2
        continue
      fi
      hash=$(jq -r '.hash' "$dir/stored.json")
      echo "replacing dashboard '$title' ($ids)" >&2
      jq --arg id "$ids" '.dashboardId = $id' "$file" >"$dir/body.json"
      as_root -X PUT --data @"$dir/body.json" \
        "$dashboards_url/$ids?folder=$folder_id&hash=$hash" >/dev/null
      ;;
    *)
      echo "$count dashboards titled '$title' in folder '$folder'; delete the extras" >&2
      exit 1
      ;;
  esac
done
