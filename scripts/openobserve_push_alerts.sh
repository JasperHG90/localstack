#!/usr/bin/env bash
# Push the Telegram destination, its message template and every alert in a
# folder to OpenObserve, so the files in git win. Run by
# terraform_data.openobserve_alerts (deployments/applications/services.tf) on
# every apply, for the same reason the dashboards are: OpenObserve keeps them in
# its own database, where Terraform cannot see a UI edit or a wiped volume.
#
# The folder holds telegram.json ({template, destination}) and alert files,
# each a JSON list of alert bodies as POST /api/v2/default/alerts takes them.
# The tunnel, the root login and the health wait work as in
# openobserve_push_dashboards.sh.
#
# THE TRAPS (OpenObserve v1.2.0, spike:openobserve-alerts/3):
# - Templates and destinations are keyed by name: a second POST gets 400. Find
#   them by name, POST when missing, PUT when they differ.
# - Alert names are not unique: a second POST mints a new id. The list's
#   ?alert_name_substring= is a substring match, so keep exact matches only and
#   fail on more than one.
# - A PUT of an unchanged alert resets its silence window, so a firing alert
#   notifies again at once. Compare the stored alert with the file and PUT only
#   when they differ.
# - The root password and the bot token may not reach a command line, where
#   `ps` shows them. Never add `set -x`.
#
# Files may hold three placeholders, filled in by bash before comparing:
# __TELEGRAM_BOT_TOKEN__ from Vault, __TELEGRAM_CHAT_ID__ from
# $TELEGRAM_CHAT_ID, and __BIFROST_UNMONITORED_KEYS__ from
# $BIFROST_UNMONITORED_KEYS, so none of them is in git.

set -euo pipefail

if [ "$#" -ne 6 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <telegram_kv_path> <alerts_dir>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
telegram_path=$5
alerts_dir=$6

: "${TELEGRAM_CHAT_ID:?TELEGRAM_CHAT_ID is not set}"

email=$(vault kv get -mount="$kv_mount" -field=email "$root_path")
password=$(vault kv get -mount="$kv_mount" -field=password "$root_path")
bot_token=$(vault kv get -mount="$kv_mount" -field=bot_token "$telegram_path")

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

# Fill in the placeholders. Quoting the replacement keeps bash from reading
# `&` in it as the matched text.
fill() {
  local body
  body=$(<"$1")
  body=${body//__TELEGRAM_BOT_TOKEN__/"$bot_token"}
  body=${body//__TELEGRAM_CHAT_ID__/"$TELEGRAM_CHAT_ID"}
  if [[ $body == *__BIFROST_UNMONITORED_KEYS__* ]]; then
    if [ -z "${BIFROST_UNMONITORED_KEYS:-}" ]; then
      echo "$1 holds __BIFROST_UNMONITORED_KEYS__ but BIFROST_UNMONITORED_KEYS is not set" >&2
      exit 1
    fi
    body=${body//__BIFROST_UNMONITORED_KEYS__/"$BIFROST_UNMONITORED_KEYS"}
  fi
  printf '%s\n' "$body"
}

# True when every value the file sets, and the length of every list in it,
# matches what OpenObserve stores. The server adds its own fields (ids, owner,
# timestamps), which the file never names.
# shellcheck disable=SC2016
same='
  def leaves: [paths((type != "object" and type != "array") or length == 0)];
  def lists: [paths(type == "array")];
  ($f | leaves | all(. as $p | ($f | getpath($p)) == ($stored | getpath($p))))
  and ($f | lists | all(. as $p | ($f | getpath($p) | length) == ($stored | getpath($p) | length)))
'
matches() {
  jq -e --slurpfile f "$1" '. as $stored | $f[0] as $f | '"$same" "$2" >/dev/null
}

# A template or destination, keyed by name in the URL.
push_named() {
  local kind=$1 file=$2 name url
  name=$(jq -er '.name' "$file")
  url=http://localhost/api/default/alerts/$kind
  if ! as_root "$url" | jq -e --arg name "$name" 'any(.[]; .name == $name)' >/dev/null; then
    echo "creating $kind '$name'" >&2
    as_root -X POST --data @"$file" "$url" >/dev/null
    return
  fi
  as_root "$url/$name" >"$dir/stored.json"
  if matches "$file" "$dir/stored.json"; then
    echo "$kind '$name' is up to date" >&2
    return
  fi
  echo "updating $kind '$name'" >&2
  as_root -X PUT --data @"$file" "$url/$name" >/dev/null
}

fill "$alerts_dir/telegram.json" >"$dir/telegram.json"
jq '.template' "$dir/telegram.json" >"$dir/template.json"
jq '.destination' "$dir/telegram.json" >"$dir/destination.json"
push_named templates "$dir/template.json"
push_named destinations "$dir/destination.json"

alerts_url=http://localhost/api/v2/default/alerts
alert="$dir/alert.json"

shopt -s nullglob
for source in "$alerts_dir"/*.json; do
  [ "$(basename "$source")" = telegram.json ] && continue
  fill "$source" >"$dir/alerts.json"
  count=$(jq -er 'length' "$dir/alerts.json")
  for i in $(seq 0 $((count - 1))); do
    jq ".[$i]" "$dir/alerts.json" >"$alert"
    name=$(jq -er '.name' "$alert")
    search=$(jq -rn --arg name "$name" '$name | @uri')
    ids=$(as_root "$alerts_url?alert_name_substring=$search" |
      jq -r --arg name "$name" '.list[] | select(.name == $name) | .alert_id')
    case $(grep -c . <<<"$ids" || true) in
      0)
        echo "creating alert '$name'" >&2
        as_root -X POST --data @"$alert" "$alerts_url" >/dev/null
        ;;
      1)
        as_root "$alerts_url/$ids" >"$dir/stored.json"
        if matches "$alert" "$dir/stored.json"; then
          echo "alert '$name' is up to date" >&2
          continue
        fi
        echo "updating alert '$name' ($ids)" >&2
        as_root -X PUT --data @"$alert" "$alerts_url/$ids" >/dev/null
        ;;
      *)
        echo "more than one alert named '$name'; delete the extras" >&2
        exit 1
        ;;
    esac
  done
done
