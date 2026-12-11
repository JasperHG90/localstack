#!/usr/bin/env bash
# Spike for openobserve-ollama-models R1: what does live Bifrost's GET /v1/models
# return on the openobserve virtual key (today allowing only
# ollama/deepseek-v4.1-flash), and without a key? Shows whether the list is
# filtered by the key's allowed_models, and how many ollama/ ids the catalog
# holds. The key goes to curl on stdin, never argv, and is never printed.
set -euo pipefail
bifrost=http://192.168.2.50:8080
dir=$(mktemp -d); trap 'rm -rf "$dir"' EXIT
key=$(vault kv get -mount=secret -field=api_key default/openobserve/bifrost)
echo "== GET /v1/models with the openobserve key"
printf 'header = "Authorization: Bearer %s"\n' "$key" |
  curl -K - -sS --max-time 30 -o "$dir/keyed.json" -w 'HTTP %{http_code}\n' "$bifrost/v1/models"
jq -r '"total ids: \(.data|length)", "ollama ids: \([.data[].id|select(startswith("ollama/"))]|length)", "providers: \([.data[].id|split("/")[0]]|unique|join(","))"' "$dir/keyed.json"
echo "-- ollama ids:"; jq -r '.data[].id|select(startswith("ollama/"))' "$dir/keyed.json"
echo "-- top-level keys and one entry:"; jq -c 'keys, .data[0]' "$dir/keyed.json"
echo "== GET /v1/models without a key"
curl -sS --max-time 30 -o "$dir/anon.json" -w 'HTTP %{http_code}\n' "$bifrost/v1/models"
jq -r 'if .data then "total ids: \(.data|length), ollama ids: \([.data[].id|select(startswith("ollama/"))]|length)" else tostring[0:200] end' "$dir/anon.json"
