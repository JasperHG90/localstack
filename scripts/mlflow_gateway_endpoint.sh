#!/bin/sh
# Create, update or delete MLflow's AI Gateway endpoint for Bifrost: a secret,
# a model definition and an endpoint, each named $GATEWAY_NAME. Run by
# terraform_data.mlflow_gateway_endpoint (deployments/applications/services.tf).
#
#   mlflow_gateway_endpoint.sh create    make what is missing, update the rest
#   mlflow_gateway_endpoint.sh destroy   delete the endpoint, model definition
#                                        and secret, in that order
#
# Reads MLFLOW_URL, TOKEN_ROLE and GATEWAY_NAME, and for create also
# GATEWAY_MODEL, GATEWAY_API_BASE and BIFROST_API_KEY. The bearer comes from
# `vault read identity/oidc/token/$TOKEN_ROLE`, so the caller's Vault token
# must be allowed to read that path.
#
# Traps: a get by a name that does not exist answers 403, not 404, so lookups
# list and match by name (spike:mlflow-bifrost/3). The token and the key reach
# curl through a file and stdin, never its arguments, and are never printed.
set -eu

[ $# -eq 1 ] || { echo "usage: $0 create|destroy" >&2; exit 2; }
: "${MLFLOW_URL:?}" "${TOKEN_ROLE:?}" "${GATEWAY_NAME:?}"
api="${MLFLOW_URL%/}/api/3.0/mlflow/gateway"

umask 077
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

token=$(vault read -field=token "identity/oidc/token/$TOKEN_ROLE")
printf 'Authorization: Bearer %s\n' "$token" > "$work/headers"
unset token

# call METHOD PATH [BODY_FILE]: leaves the response body in $work/body and
# exits on anything but a 2xx.
call() {
  method=$1
  path=$2
  if [ $# -eq 3 ]; then set -- --data-binary "@$3"; else set --; fi
  status=$(curl -sS -X "$method" -H "@$work/headers" -H 'Content-Type: application/json' \
    -o "$work/body" -w '%{http_code}' "$@" "$api/$path") || {
    echo "$method $path: request failed" >&2
    exit 1
  }
  case $status in
  2??) ;;
  *)
    echo "$method $path: HTTP $status $(jq -r '"\(.error_code // "") \(.message // "")"' "$work/body" 2>/dev/null | cut -c1-300)" >&2
    exit 1
    ;;
  esac
}

# id_of KIND ITEMS NAME_FIELD ID_FIELD: the id of the object named
# $GATEWAY_NAME, or nothing when there is none.
id_of() {
  call GET "$1/list"
  jq -r --arg items "$2" --arg field "$3" --arg id "$4" --arg name "$GATEWAY_NAME" \
    '[.[$items] // [] | .[] | select(.[$field] == $name)][0][$id] // empty' "$work/body"
}

# upsert KIND RESPONSE_KEY ID_FIELD ID: create the object $work/req describes,
# or update the one with that id. Prints the object's id.
upsert() {
  if [ -z "$4" ]; then
    jq --arg name "$GATEWAY_NAME" '. + {name: $name}' "$work/req" > "$work/create"
    call POST "$1/create" "$work/create"
    echo "created $1 $GATEWAY_NAME" >&2
  else
    jq --arg field "$3" --arg id "$4" '. + {($field): $id}' "$work/req" > "$work/update"
    call POST "$1/update" "$work/update"
    echo "updated $1 $GATEWAY_NAME" >&2
  fi
  jq -r --arg key "$2" --arg field "$3" '.[$key][$field] // empty' "$work/body"
}

create() {
  : "${GATEWAY_MODEL:?}" "${GATEWAY_API_BASE:?}" "${BIFROST_API_KEY:?}"
  export BIFROST_API_KEY

  # A secret is created with `secret_name` and a provider, which update does
  # not take, so it skips upsert.
  secret_id=$(id_of secrets secrets secret_name secret_id)
  if [ -z "$secret_id" ]; then
    jq -n --arg name "$GATEWAY_NAME" --arg base "$GATEWAY_API_BASE" \
      '{secret_name: $name, provider: "openai", secret_value: {api_key: env.BIFROST_API_KEY}, auth_config: {api_base: $base}}' \
      > "$work/req"
    call POST secrets/create "$work/req"
    secret_id=$(jq -r '.secret.secret_id // empty' "$work/body")
    echo "created secrets $GATEWAY_NAME" >&2
  else
    jq -n --arg id "$secret_id" --arg base "$GATEWAY_API_BASE" \
      '{secret_id: $id, secret_value: {api_key: env.BIFROST_API_KEY}, auth_config: {api_base: $base}}' \
      > "$work/req"
    call POST secrets/update "$work/req"
    echo "updated secrets $GATEWAY_NAME" >&2
  fi
  [ -n "$secret_id" ] || { echo "secrets/create returned no secret_id" >&2; exit 1; }

  model_id=$(id_of model-definitions model_definitions name model_definition_id)
  jq -n --arg secret "$secret_id" --arg model "$GATEWAY_MODEL" \
    '{secret_id: $secret, provider: "openai", model_name: $model}' > "$work/req"
  model_id=$(upsert model-definitions model_definition model_definition_id "$model_id")
  [ -n "$model_id" ] || { echo "model-definitions returned no model_definition_id" >&2; exit 1; }

  endpoint_id=$(id_of endpoints endpoints name endpoint_id)
  jq -n --arg model "$model_id" \
    '{model_configs: [{model_definition_id: $model, linkage_type: "PRIMARY", weight: 1}]}' > "$work/req"
  endpoint_id=$(upsert endpoints endpoint endpoint_id "$endpoint_id")
  [ -n "$endpoint_id" ] || { echo "endpoints returned no endpoint_id" >&2; exit 1; }
}

# remove KIND ITEMS NAME_FIELD ID_FIELD
remove() {
  id=$(id_of "$@")
  if [ -z "$id" ]; then
    echo "no $1 named $GATEWAY_NAME" >&2
    return 0
  fi
  jq -n --arg field "$4" --arg id "$id" '{($field): $id}' > "$work/req"
  call DELETE "$1/delete" "$work/req"
  echo "deleted $1 $GATEWAY_NAME" >&2
}

destroy() {
  remove endpoints endpoints name endpoint_id
  remove model-definitions model_definitions name model_definition_id
  remove secrets secrets secret_name secret_id
}

case $1 in
create) create ;;
destroy) destroy ;;
*)
  echo "usage: $0 create|destroy" >&2
  exit 2
  ;;
esac
