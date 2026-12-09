#!/usr/bin/env bash
# Create or replace one OpenObserve dashboard from a JSON file, by exact title
# inside a named folder. Spike draft for terraform_data local-exec.
#
# THE TRAPS (OpenObserve v1.2.0, spike:tempo-to-openobserve):
# - POST ignores any dashboardId in the body and mints a new one, and titles
#   need not be unique, so a second POST makes a duplicate. Find the existing
#   dashboard by exact title, then PUT.
# - The list's ?title= filter is a substring match: filter exactly with jq.
# - PUT needs ?hash=<current hash>: none gets 500, a stale one 409.
# - Folder ids are minted too. Folder names are unique per org (400 on repeat).
# - The login goes to curl on stdin (-K -), never argv.
#
# usage: O2_EMAIL=... O2_PASSWORD=... $0 <base_url> <folder_name> <dashboard.json>
set -euo pipefail
if [ "$#" -ne 3 ]; then
  echo "usage: $0 <base_url> <folder_name> <dashboard.json>" >&2
  exit 64
fi
base=$1
folder=$2
file=$3
org=default

o2() {
  printf 'user = "%s:%s"\n' "$O2_EMAIL" "$O2_PASSWORD" |
    curl -K - -fsS --max-time 30 -H 'Content-Type: application/json' "$@"
}

title=$(jq -er '.title' "$file")

find_folder() {
  o2 "$base/api/v2/$org/folders/dashboards" |
    jq -r --arg n "$folder" '.list[] | select(.name == $n) | .folderId'
}
folder_id=$(find_folder)
if [ -z "$folder_id" ]; then
  echo "creating dashboard folder '$folder'" >&2
  o2 -X POST --data "$(jq -n --arg n "$folder" '{name: $n, description: $n}')" \
    "$base/api/v2/$org/folders/dashboards" >/dev/null
  folder_id=$(find_folder)
fi

q=$(jq -rn --arg t "$title" '$t | @uri')
matches=$(o2 "$base/api/$org/dashboards?folder=$folder_id&title=$q" |
  jq -c --arg t "$title" '[.dashboards[] | select(.title == $t) | {id: .dashboard_id, hash: .hash}]')
count=$(jq 'length' <<<"$matches")

case $count in
  0)
    echo "creating dashboard '$title' in '$folder'" >&2
    o2 -X POST --data @"$file" "$base/api/$org/dashboards?folder=$folder_id" >/dev/null
    ;;
  1)
    id=$(jq -r '.[0].id' <<<"$matches")
    hash=$(jq -r '.[0].hash' <<<"$matches")
    echo "replacing dashboard '$title' ($id) in '$folder'" >&2
    # stdin already carries curl's login config, so the body goes via a file.
    body=$(mktemp)
    trap 'rm -f "$body"' EXIT
    jq --arg id "$id" '.dashboardId = $id' "$file" >"$body"
    o2 -X PUT --data @"$body" "$base/api/$org/dashboards/$id?folder=$folder_id&hash=$hash" >/dev/null
    ;;
  *)
    echo "$count dashboards titled '$title' in '$folder'; delete the extras" >&2
    exit 1
    ;;
esac
