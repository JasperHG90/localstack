#!/usr/bin/env bash
# Push OpenObserve's score configs, scorers, eval jobs, datasets and prompt
# folders from git, so the files win over a UI edit or a wiped volume. Run by
# terraform_data.openobserve_evals (deployments/applications/services.tf) on
# every apply. The tunnel, the root login and the health wait work as in
# openobserve_push_alerts.sh. The file format is in the evals folder's
# README.md.
#
# Files name each other, never an OpenObserve id: a scorer names its score
# config and its provider, a job names its scorers. The script looks each name
# up and puts the id in the body it sends.
#
# Every PUT bumps an object's version, even with an unchanged body
# (spike:openobserve-evals-from-git/4), so the script compares the stored
# object with the file and writes only on a difference. To compare, it drops
# the fields the server owns, treats null as absent and, for a scorer, lifts the
# flat GET row back into the file's `scorer` block
# (spike:openobserve-evals-from-git/6). A second POST of a job name makes a
# duplicate, and activating an active job answers 400, so neither is ever sent
# (spike:openobserve-evals-from-git/3).
#
# An unknown filter operator is stored without complaint and then matches every
# span, so every file is checked before the first write.
#
# The root password may not reach a command line, where `ps` shows it. Never
# add `set -x`.

set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "usage: $0 <ssh_target> <ssh_key> <kv_mount> <root_kv_path> <evals_dir>" >&2
  exit 64
fi
ssh_target=$1
ssh_key=$2
kv_mount=$3
root_path=$4
evals=$5

operators='["=", "!=", "contains", "not_contains"]'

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

files() { # <kind>: the kind's files, none when the folder is empty
  find "$evals/$1" -maxdepth 1 -name '*.json' 2>/dev/null | sort
}

# Checks that need no OpenObserve run first, so a bad file fails fast.
for kind in score_configs scorers eval_jobs datasets prompt_folders; do
  for file in $(files "$kind"); do
    jq -e '.name | type == "string" and . != ""' "$file" >/dev/null ||
      { echo "$file: needs a name" >&2; exit 1; }
  done
  dupes=$(files "$kind" | xargs -r jq -rs '[.[].name] | group_by(.) | map(select(length > 1)[0]) | join(" ")')
  if [ -n "$dupes" ]; then
    echo "$kind: name used by more than one file: $dupes" >&2
    exit 1
  fi
done
jq -s '[.[].name]' $(files score_configs) /dev/null >"$dir/config_names.json"
jq -s '[.[].name]' $(files scorers) /dev/null >"$dir/scorer_names.json"
for file in $(files scorers); do
  template=$(dirname "$file")/$(jq -r '.templateFile // ""' "$file")
  if [ ! -f "$template" ]; then
    echo "$file: templateFile $template not found" >&2
    exit 1
  fi
  jq -e --slurpfile names "$dir/config_names.json" \
    '.type == "llm_judge" and (.provider | type == "string") and (.scoreConfig as $c | $names[0] | index($c))' \
    "$file" >/dev/null ||
    { echo "$file: needs type llm_judge, a provider, and a scoreConfig that a file in score_configs names" >&2; exit 1; }
done
for file in $(files eval_jobs); do
  # Every node must be a group of nodes or a condition with an allowed
  # operator: a condition with no operator, or a node of another filterType,
  # would reach OpenObserve unchecked.
  # shellcheck disable=SC2016
  jq -r --argjson ops "$operators" '
    def problems:
      if type != "object" then "a node that is not an object"
      elif .filterType == "group" then
        if (.conditions | type) == "array" and (.conditions | length) > 0
        then .conditions[] | problems else "a group with no conditions" end
      elif .filterType == "condition" then
        if (.operator | type) == "string" and (.operator as $o | $ops | index($o))
        then empty else "operator \(.operator | tojson) on \(.column | tojson)" end
      else "filterType \(.filterType | tojson)" end;
    [.filterCondition.conditions | problems] | .[]' "$file" >"$dir/bad.txt"
  if [ -s "$dir/bad.txt" ]; then
    echo "$file: filter not allowed: $(paste -sd ';' "$dir/bad.txt") (operators allowed: $operators)" >&2
    exit 1
  fi
  jq -e --slurpfile names "$dir/scorer_names.json" \
    '(.scorers | type == "array" and length > 0)
      and all(.scorers[]; (.name as $n | $names[0] | index($n)) and (.inputMapping | type == "object"))' \
    "$file" >/dev/null ||
    { echo "$file: every entry in scorers needs a name that a file in scorers names, and an inputMapping" >&2; exit 1; }
  jq -e '.paused | type == "boolean" or . == null' "$file" >/dev/null ||
    { echo "$file: paused must be true or false" >&2; exit 1; }
done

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

api=http://localhost/api/default
for kind in providers score_configs scorers eval_jobs datasets; do
  as_root "$api/$kind" >"$dir/$kind.json"
done
prompt_folders=http://localhost/api/v2/default/folders/prompts
as_root "$prompt_folders" >"$dir/prompt_folders.json"

# Checks against what OpenObserve holds, still before the first write.
for file in $(files scorers); do
  provider=$(jq -r .provider "$file")
  if ! jq -e --arg n "$provider" 'any(.list[]; .name == $n)' "$dir/providers.json" >/dev/null; then
    echo "$file: provider $provider does not exist in OpenObserve" >&2
    exit 1
  fi
done
for file in $(files score_configs); do
  if ! jq -e --slurpfile f "$file" \
    '[.list[] | select(.name == $f[0].name)][0] | . == null or .dataType == $f[0].dataType' \
    "$dir/score_configs.json" >/dev/null; then
    echo "$file: dataType differs from the stored score config, and OpenObserve cannot change it" >&2
    exit 1
  fi
done

# The stored row in the file's shape: no server-owned fields, no nulls.
# shellcheck disable=SC2016
normal='def normal: with_entries(select(.value != null
    and ([.key] | inside(["id", "entityId", "version", "createdAt", "updatedAt",
      "createdBy", "updatedBy", "status", "health", "pipelineId", "orgId", "isActive"]) | not)));
  def scorer_shape: normal | del(.referenceBased, .variables)
    | {scorer: ({type: .scorerType} + {template, producesScoreConfigId, producesScoreConfigVersion, params})}
      + del(.scorerType, .template, .producesScoreConfigId, .producesScoreConfigVersion, .params);'

stored() { # <kind> <name>: the stored row, or null
  jq --arg n "$2" '[.list[] | select(.name == $n)][0]' "$dir/$1.json"
}

# changed <shape> <stored> <body>: exit 0 when the body differs from the stored row.
changed() {
  ! jq -en --argjson s "$2" --argjson b "$3" "$normal"' ($s | '"$1"') == ($b | normal)' >/dev/null
}

echo "{}" >"$dir/configs.json"
echo "{}" >"$dir/scorer_ids.json"

# remember <file> <name> <row> <fields>: keep the row's fields under name.
remember() {
  jq --arg n "$2" --argjson r "$3" ". + {(\$n): (\$r | $4)}" "$1" >"$1.new"
  mv "$1.new" "$1"
}

for file in $(files score_configs); do
  name=$(jq -r .name "$file")
  body=$(jq -c . "$file")
  row=$(stored score_configs "$name")
  if [ "$row" = null ]; then
    echo "creating score config $name" >&2
    row=$(as_root -X POST --data "@$file" "$api/score_configs")
  elif changed normal "$row" "$body"; then
    echo "updating score config $name" >&2
    jq 'del(.dataType)' "$file" >"$dir/body.json"
    row=$(as_root -X PUT --data @"$dir/body.json" "$api/score_configs/$(jq -r .entityId <<<"$row")")
  fi
  remember "$dir/configs.json" "$name" "$row" '{entityId, version}'
done

for file in $(files scorers); do
  name=$(jq -r .name "$file")
  config=$(jq -r .scoreConfig "$file")
  provider_id=$(jq -r --arg n "$(jq -r .provider "$file")" '[.list[] | select(.name == $n)][0].id' "$dir/providers.json")
  jq --rawfile t "$(dirname "$file")/$(jq -r .templateFile "$file")" \
    --slurpfile c "$dir/configs.json" --arg config "$config" --arg pid "$provider_id" \
    '{name, description, scorer: {type, template: $t, producesScoreConfigId: $c[0][$config].entityId,
      producesScoreConfigVersion: $c[0][$config].version, params: ({provider_id: $pid} + .params)}}' \
    "$file" >"$dir/body.json"
  row=$(stored scorers "$name")
  if [ "$row" = null ]; then
    echo "creating scorer $name" >&2
    row=$(as_root -X POST --data @"$dir/body.json" "$api/scorers")
  elif changed scorer_shape "$row" "$(jq -c . "$dir/body.json")"; then
    echo "updating scorer $name" >&2
    row=$(as_root -X PUT --data @"$dir/body.json" "$api/scorers/$(jq -r .entityId <<<"$row")")
  fi
  remember "$dir/scorer_ids.json" "$name" "$row" .entityId
done

for file in $(files eval_jobs); do
  name=$(jq -r .name "$file")
  jq --slurpfile ids "$dir/scorer_ids.json" \
    'del(.paused) + {scorers: [.scorers[] | $ids[0][.name]],
      inputMapping: ([.scorers[] | {($ids[0][.name]): .inputMapping}] | add),
      spanSelectors: (.spanSelectors // []), spanSelectorBindings: (.spanSelectorBindings // {}),
      traceConfig: (.traceConfig // null), sessionConfig: (.sessionConfig // null)}' \
    "$file" >"$dir/body.json"
  row=$(stored eval_jobs "$name")
  if [ "$row" = null ]; then
    echo "creating eval job $name" >&2
    row=$(as_root -X POST --data @"$dir/body.json" "$api/eval_jobs")
  elif changed normal "$row" "$(jq -c . "$dir/body.json")"; then
    echo "updating eval job $name" >&2
    as_root -X PUT --data @"$dir/body.json" "$api/eval_jobs/$(jq -r .id <<<"$row")" >/dev/null
  fi
  status=$(jq -r .status <<<"$row")
  if jq -e .paused "$file" >/dev/null; then
    if [ "$status" = active ]; then
      echo "pausing eval job $name" >&2
      as_root -X POST --data '{}' "$api/eval_jobs/$(jq -r .id <<<"$row")/pause" >/dev/null
    fi
  elif [ "$status" != active ]; then
    echo "activating eval job $name" >&2
    as_root -X POST --data '{}' "$api/eval_jobs/$(jq -r .id <<<"$row")/activate" >/dev/null
  fi
done

for file in $(files datasets); do
  name=$(jq -r .name "$file")
  body=$(jq -c '{name, description, tags: (.tags // [])}' "$file")
  row=$(stored datasets "$name")
  if [ "$row" = null ]; then
    echo "creating dataset $name" >&2
    as_root -X POST --data "$body" "$api/datasets" >/dev/null
  elif [ "$(jq -c '{name, description, tags: (.tags // [])}' <<<"$row")" != "$body" ]; then
    echo "updating dataset $name" >&2
    as_root -X PUT --data "$body" "$api/datasets/$(jq -r .id <<<"$row")" >/dev/null
  fi
done

# A prompt folder is only made: the prompts in it belong to whoever saves them.
for file in $(files prompt_folders); do
  name=$(jq -r .name "$file")
  if [ "$(stored prompt_folders "$name")" = null ]; then
    echo "creating prompt folder $name" >&2
    as_root -X POST --data "$(jq -c '{name, description}' "$file")" "$prompt_folders" >/dev/null
  fi
done
