#!/usr/bin/env bash
# Spike: RFC 8693 on-behalf-of token exchange on Community Vault.
# Vault 2.0.3 and Nomad 2.0.4 dev agents, the cluster's versions. Everything
# runs on 127.0.0.1 and stops on exit. Run: ./run.sh > results.txt
# KEEP=1 ./run.sh leaves it running afterwards for a walk through in a browser.
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
BIN=/home/vscode/.localstack/bin
# The localstack shims swap in the cluster token; call the binaries directly.
vault() { "$BIN/vault" "$@"; }
nomad() { "$BIN/nomad" "$@"; }
export VAULT_ADDR=http://127.0.0.1:18200 VAULT_TOKEN=root NOMAD_ADDR=http://127.0.0.1:14646
VAULT_TLS=https://127.0.0.1:18443   # Vault behind the TLS front: issuers, browser
STS=https://127.0.0.1:18444         # the token-exchange service behind the TLS front
API=https://127.0.0.1:18445         # the mock API behind the TLS front
AGENT_REDIRECT=http://127.0.0.1:9999/callback
export SSL_CERT_FILE=$HERE/tls/ca.pem
PIDS=()
cleanup() { kill "${PIDS[@]}" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT
rm -rf nomad-data tls ./*.log ./*.out && mkdir -p tls nomad-data

# Build the token service, the mock API and the TLS front with Go in Docker,
# so Go need not be installed.
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e GOCACHE=/tmp/gocache -e GOPATH=/tmp/gopath \
  -v "$HERE":/src -w /src golang:1.24 sh -c 'CGO_ENABLED=0 go build -o bin/ ./cmd/...'

# --- TLS: a test CA and one cert for 127.0.0.1 ---------------------------
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 1 -subj /CN=spike-ca \
  -keyout tls/ca.key -out tls/ca.pem 2>/dev/null
openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=127.0.0.1 \
  -keyout tls/key.pem -out tls/req.csr 2>/dev/null
openssl x509 -req -in tls/req.csr -CA tls/ca.pem -CAkey tls/ca.key -CAcreateserial -days 1 \
  -extfile <(echo subjectAltName=IP:127.0.0.1) -out tls/cert.pem 2>/dev/null

"$BIN/vault" server -dev -dev-root-token-id=root -dev-listen-address=127.0.0.1:18200 >vault.log 2>&1 &
PIDS+=($!)
bin/tlsfront tls/cert.pem tls/key.pem 127.0.0.1:18443=http://127.0.0.1:18200 127.0.0.1:18444=http://127.0.0.1:18300 127.0.0.1:18445=http://127.0.0.1:18400 >tlsfront.log 2>&1 &
PIDS+=($!)
until vault status >/dev/null 2>&1; do sleep 0.2; done
echo "$(vault version | cut -d' ' -f1-2), $(nomad version | head -1)"

# --- the person: alice in group readers, may withdraw her own consent ----
cat <<'EOF' | vault policy write obo-consent - >/dev/null
# ACL templating: each person may write only under their own entity id.
path "obo/data/revoked/consent/{{identity.entity.id}}/*" { capabilities = ["create", "update"] }
EOF
vault auth enable userpass >/dev/null
vault write auth/userpass/users/alice password=pw token_policies=default,obo-consent >/dev/null
ALICE=$(vault login -token-only -method=userpass username=alice password=pw)
ALICE_ID=$(VAULT_TOKEN=$ALICE vault token lookup -format=json | jq -r .data.entity_id)
vault write identity/group name=readers member_entity_ids="$ALICE_ID" >/dev/null
PEOPLE_ID=$(vault write -field=id identity/group name=people member_entity_ids="$ALICE_ID")

# --- the OIDC provider people sign in through, one client per agent -----
vault write identity/oidc/config issuer=$VAULT_TLS >/dev/null 2>&1
vault write identity/oidc/key/lab allowed_client_ids='*' algorithm=RS256 >/dev/null
vault write identity/oidc/scope/groups template='{"groups": {{identity.entity.groups.names}}}' >/dev/null
# Only members of `people` may sign in to an agent's client, so a machine
# (an agent's own AppRole, a Nomad job) can never become the "person".
vault write identity/oidc/assignment/people group_ids="$PEOPLE_ID" >/dev/null
for a in hermes agent-b; do
  vault write identity/oidc/client/$a key=lab assignments=people client_type=confidential id_token_ttl=10m \
    redirect_uris="$STS/callback,$AGENT_REDIRECT" >/dev/null
done
HERMES_CLIENT=$(vault read -field=client_id identity/oidc/client/hermes)
HERMES_SECRET=$(vault read -field=client_secret identity/oidc/client/hermes)
B_CLIENT=$(vault read -field=client_id identity/oidc/client/agent-b)
vault write identity/oidc/provider/lab issuer=$VAULT_TLS allowed_client_ids="$HERMES_CLIENT,$B_CLIENT" scopes_supported=groups >/dev/null 2>&1
SUBJECT_ISSUER=$(curl -sf $VAULT_TLS/v1/identity/oidc/provider/lab/.well-known/openid-configuration | jq -r .issuer)
ACTOR_ISSUER=$(curl -sf $VAULT_TLS/v1/identity/oidc/.well-known/openid-configuration | jq -r .issuer)

# --- agents and services prove who they are with Vault identity tokens --
vault write identity/oidc/key/agents allowed_client_ids=obo-sts algorithm=RS256 >/dev/null
vault auth enable approle >/dev/null
for a in hermes agent-b; do
  vault write identity/oidc/role/agent-$a key=agents client_id=obo-sts ttl=5m template="{\"agent\": \"$a\"}" >/dev/null
  printf 'path "identity/oidc/token/agent-%s" { capabilities = ["read"] }\n' $a | vault policy write agent-$a - >/dev/null
  vault write auth/approle/role/$a token_policies=agent-$a >/dev/null
done
for svc in mock-api other-api; do
  vault write identity/oidc/role/service-$svc key=agents client_id=obo-sts ttl=5m template="{\"service\": \"$svc\"}" >/dev/null
  printf 'path "identity/oidc/token/service-%s" { capabilities = ["read"] }\n' $svc | vault policy write service-$svc - >/dev/null
  vault write auth/approle/role/$svc token_policies=service-$svc >/dev/null
done
approle_login() {
  local rid sid
  rid=$(vault read -field=role_id auth/approle/role/$1/role-id)
  sid=$(vault write -f -field=secret_id auth/approle/role/$1/secret-id)
  vault write -field=token auth/approle/login role_id="$rid" secret_id="$sid"
}
HERMES_VT=$(approle_login hermes)
B_VT=$(approle_login agent-b)
actor_token() { VAULT_TOKEN=$1 vault read -field=token identity/oidc/token/$2; }
HERMES_AT=$(actor_token "$HERMES_VT" agent-hermes)
B_AT=$(actor_token "$B_VT" agent-agent-b)
actor_token "$(approle_login mock-api)" service-mock-api >mockapi-identity.out
OTHER_SVC=$(actor_token "$(approle_login other-api)" service-other-api)

# --- Transit key, KV store, and the service's own narrow policy ---------
vault secrets enable transit >/dev/null
vault write -f transit/keys/obo type=ecdsa-p256 >/dev/null
vault secrets enable -path=obo -version=2 kv >/dev/null
cat <<'EOF' | vault policy write obo-sts - >/dev/null
path "transit/sign/obo"            { capabilities = ["update"] }
path "transit/keys/obo"            { capabilities = ["read"] }
path "obo/data/used/*"             { capabilities = ["create", "read"] }
path "obo/data/granted/*"          { capabilities = ["create", "update", "read"] }
path "obo/data/revoked/*"          { capabilities = ["read"] }
path "obo/data/revoked/jti/*"      { capabilities = ["create", "update", "read"] }
path "identity/oidc/client/hermes"  { capabilities = ["read"] }
path "identity/oidc/client/agent-b" { capabilities = ["read"] }
EOF

# --- Nomad: the service logs in on jwt-nomad, as cluster jobs do --------
cat >nomad.hcl <<EOF
data_dir = "$HERE/nomad-data"
ports { http = 14646  rpc = 14647  serf = 14648 }
plugin "raw_exec" { config { enabled = true } }
vault {
  enabled               = true
  address               = "$VAULT_ADDR"
  jwt_auth_backend_path = "jwt-nomad"
  default_identity {
    aud = ["vault.io"]
    ttl = "1h"
  }
}
EOF
env -u VAULT_TOKEN "$BIN/nomad" agent -dev -bind 127.0.0.1 -config nomad.hcl >nomad.log 2>&1 &
PIDS+=($!)
until curl -sf $NOMAD_ADDR/.well-known/jwks.json >/dev/null; do sleep 0.3; done
vault auth enable -path=jwt-nomad jwt >/dev/null
vault write auth/jwt-nomad/config jwks_url=$NOMAD_ADDR/.well-known/jwks.json jwt_supported_algs=RS256,EdDSA default_role=obo-sts >/dev/null
# Same shape as the cluster's per-job roles (machine_roles.tf), but a
# 15 s period instead of 1800 so the run can watch Nomad renew it.
vault write auth/jwt-nomad/role/obo-sts - >/dev/null <<'EOF'
{
  "role_type": "jwt",
  "bound_audiences": ["vault.io"],
  "bound_claims": {"nomad_namespace": "default", "nomad_job_id": "obo-sts"},
  "user_claim": "/nomad_job_id",
  "user_claim_json_pointer": true,
  "claim_mappings": {"nomad_namespace": "nomad_namespace", "nomad_job_id": "nomad_job_id", "nomad_task": "nomad_task"},
  "token_type": "service",
  "token_policies": ["obo-sts"],
  "token_period": 15
}
EOF

cat >sts.json <<EOF
{
  "issuer": "$STS", "listen": "127.0.0.1:18300",
  "vault_addr": "$VAULT_TLS", "vault_ui": "$VAULT_TLS", "provider": "lab",
  "transit_mount": "transit", "transit_key": "obo", "kv_mount": "obo",
  "subject_issuer": "$SUBJECT_ISSUER",
  "actor_issuer": "$ACTOR_ISSUER", "actor_audience": "obo-sts",
  "ttl_seconds": 300, "grant_ttl_seconds": 28800, "max_chain": 3, "key_cache_seconds": 2,
  "agents": {
    "hermes":  {"client": "hermes",  "audiences": {"mock-api": ["read"], "agent:agent-b": ["read"]}},
    "agent-b": {"client": "agent-b", "audiences": {"mock-api": ["read", "write"], "other-api": ["read"]}}
  }
}
EOF
cat >sts.nomad.hcl <<EOF
job "obo-sts" {
  datacenters = ["dc1"]
  group "sts" {
    task "sts" {
      driver = "raw_exec"
      vault { role = "obo-sts" }
      env {
        VAULT_TOKEN_FILE = "\${NOMAD_SECRETS_DIR}/vault_token"
        SSL_CERT_FILE    = "$SSL_CERT_FILE"
      }
      config {
        command = "$HERE/bin/sts"
        args    = ["$HERE/sts.json"]
      }
    }
  }
}
EOF
nomad job run -detach sts.nomad.hcl >/dev/null
for i in $(seq 1 100); do curl -sf $STS/.well-known/jwks.json >/dev/null 2>&1 && break; sleep 0.3; done
ALLOC=$(nomad job allocs -json obo-sts | jq -r '.[0].ID')
curl -sf $STS/.well-known/jwks.json >/dev/null || { nomad alloc logs -stderr "$ALLOC" sts; nomad alloc status "$ALLOC" | tail -15; exit 1; }
STS_TOKEN_FILE=nomad-data/alloc/$ALLOC/sts/secrets/vault_token

STS_ISSUER=$STS AUDIENCE=mock-api ALLOWED_AGENTS=hermes,agent-b LISTEN=127.0.0.1:18400 \
  SERVICE_TOKEN_FILE=$HERE/mockapi-identity.out bin/mockapi >mockapi.log 2>&1 &
PIDS+=($!)
until curl -s $API >/dev/null; do sleep 0.2; done

# --- helpers --------------------------------------------------------------
decode() { local s; s=$(cut -d. -f"$1" <<<"$2" | tr '_-' '/+'); while (( ${#s} % 4 )); do s+="="; done; base64 -d <<<"$s"; }
claim() { decode 2 "$2" | jq -r "$1"; }
exchange() { # subject actor audience [scope]
  curl -s $STS/token -d grant_type=urn:ietf:params:oauth:grant-type:token-exchange \
    --data-urlencode subject_token="$1" -d subject_token_type=urn:ietf:params:oauth:token-type:jwt \
    --data-urlencode actor_token="$2" --data-urlencode audience="$3" ${4:+--data-urlencode scope="$4"}
}
tok() { jq -r .access_token; }
call() { curl -s -o body.out -w '%{http_code}' -H "Authorization: Bearer $1" "$API/whoami${2:-}"; echo " $(cat body.out)"; }
revoke() { curl -s -o /dev/null -w '%{http_code}' $STS/revoke --data-urlencode token="$1" --data-urlencode actor_token="$2"; }
introspect() { curl -s $STS/introspect -H "Authorization: Bearer $2" --data-urlencode token="$1"; }
id_token_for() { # person-vault-token client-id client-secret: sign in without a browser
  local code
  code=$(curl -sf -H "X-Vault-Token: $1" -G $VAULT_TLS/v1/identity/oidc/provider/lab/authorize \
    --data-urlencode client_id="$2" --data-urlencode scope="openid groups" \
    --data-urlencode redirect_uri=$AGENT_REDIRECT -d response_type=code -d state=s -d nonce=n | jq -r .code)
  curl -sf -u "$2:$3" $VAULT_TLS/v1/identity/oidc/provider/lab/token \
    -d grant_type=authorization_code --data-urlencode code="$code" --data-urlencode redirect_uri=$AGENT_REDIRECT | jq -r .id_token
}
poll() { curl -s $STS/token -d grant_type=urn:ietf:params:oauth:grant-type:device_code \
  --data-urlencode device_code="$1" --data-urlencode actor_token="$2"; }
# device_login AGENT_ACTOR_TOKEN: the whole headless flow, run in this shell
# so the steps it records stay visible; leaves the grant response in GRANT.
device_login() {
  local start q
  start=$(curl -s $STS/device/authorize --data-urlencode actor_token="$1")
  DEVICE_CODE=$(jq -r .device_code <<<"$start") USER_CODE=$(jq -r .user_code <<<"$start")
  # The person's browser: open the page (it sets a cookie), press the button.
  rm -f jar.out
  CONSENT_HEADERS=$(curl -s -D - -o page.out -c jar.out "$(jq -r .verification_uri_complete <<<"$start")")
  CONSENT_PAGE=$(cat page.out)
  CSRF=$(grep -o 'name="csrf" value="[^"]*"' page.out | cut -d'"' -f4)
  POLL_PENDING=$(poll "$DEVICE_CODE" "$1")
  CONSENT_REDIRECT=$(curl -s -o /dev/null -w '%{redirect_url}' -b jar.out $STS/consent -d user_code="$USER_CODE" -d csrf="$CSRF")
  # Vault's UI, once alice is signed in, calls this API with her token.
  q=${CONSENT_REDIRECT#*\?}
  CODE_JSON=$(curl -s -H "X-Vault-Token: $ALICE" "$VAULT_TLS/v1/identity/oidc/provider/lab/authorize?$q")
  CALLBACK_URL="$STS/callback?code=$(jq -r .code <<<"$CODE_JSON")&state=$(jq -r .state <<<"$CODE_JSON")"
  CALLBACK=$(curl -s -w ' %{http_code}' "$CALLBACK_URL")
  GRANT=$(poll "$DEVICE_CODE" "$1")
}
# The person writes any field; this one is an hour in the past on purpose.
# The service ignores it and uses the time Vault stamps on the record.
consent_withdraw() { VAULT_TOKEN=$ALICE vault kv put -mount=obo "revoked/consent/$1/$2" revoked_at="$(( $(date +%s) - 3600 ))" 2>&1 || true; }

PASS=0 FAIL=0
check() { # name expected actual
  if [[ "$3" == *"$2"* ]]; then PASS=$((PASS+1)); echo "ok   $1"; else FAIL=$((FAIL+1)); echo "FAIL $1: want '$2', got: $3"; fi
}
section() { echo; echo "== $1"; }

section "Vault login through Nomad (jwt-nomad)"
LOOKUP=$(VAULT_TOKEN=$(cat "$STS_TOKEN_FILE") vault token lookup -format=json)
check "N1 the service's token came from auth/jwt-nomad/login" 'auth/jwt-nomad/login' "$(jq -r .data.path <<<"$LOOKUP")"
check "N2 its policies are default and obo-sts only" '["default","obo-sts"]' "$(jq -c .data.policies <<<"$LOOKUP")"
ACCESSOR=$(jq -r .data.accessor <<<"$LOOKUP")
sleep 20  # longer than the 15 s period: the token lives only if Nomad renews it
LOOKUP2=$(VAULT_TOKEN=$(cat "$STS_TOKEN_FILE") vault token lookup -format=json 2>&1 || true)
check "N3 Nomad renewed the token past its period" "$ACCESSOR" "$(jq -r .data.accessor <<<"$LOOKUP2" 2>/dev/null || echo "$LOOKUP2")"

section "TLS"
jq '.issuer="http://127.0.0.1:18444"' sts.json >sts-http.out
check "T1 the service refuses an http issuer" 'issuer must be https' "$(timeout 5 bin/sts sts-http.out 2>&1 || true)"
check "T2 the mock API refuses an http issuer" 'must be https' "$(STS_ISSUER=http://x LISTEN=127.0.0.1:0 timeout 5 bin/mockapi 2>&1 || true)"

section "Direct path: the agent holds the ID token"
ID1=$(id_token_for "$ALICE" "$HERMES_CLIENT" "$HERMES_SECRET")
check "D1 an ID token cannot go straight to an API" 'trades only for a grant' "$(exchange "$ID1" "$HERMES_AT" mock-api)"
check "D2 agent-b cannot trade hermes's ID token" 'issued to another client' "$(exchange "$ID1" "$B_AT" agent:agent-b)"
G1=$(exchange "$ID1" "$HERMES_AT" agent:hermes | tok)
check "D3 hermes trades it for a grant" '"aud":"agent:hermes"' "$(decode 2 "$G1")"
check "D4 the grant's issuer is https" "\"iss\":\"$STS\"" "$(decode 2 "$G1")"
check "D5 the grant lasts 8 hours" '28800' "$(claim '.exp - .iat' "$G1")"
check "D6 the same ID token cannot be traded twice" 'already used' "$(exchange "$ID1" "$HERMES_AT" agent:hermes)"
ID2=$(id_token_for "$ALICE" "$HERMES_CLIENT" "$HERMES_SECRET")
RACE=(); for i in 1 2 3 4 5; do exchange "$ID2" "$HERMES_AT" agent:hermes >race-$i.out & RACE+=($!); done; wait "${RACE[@]}"
check "D7 five racing trades of one ID token: exactly one wins" '1' "$(grep -l access_token race-*.out | wc -l)"
ID3=$(id_token_for "$ALICE" "$HERMES_CLIENT" "$HERMES_SECRET")
exchange "$ID3" "$HERMES_AT" agent:hermes >/dev/null
SIG=$(cut -d. -f3 <<<"$ID3")
# RS256: 256 bytes in 342 base64url characters leaves 4 spare bits in the
# last one. Keep its top 2 bits, change the low 4: same bytes, new string.
B64=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_
v=$(( $(expr index "$B64" "${SIG: -1}") - 1 )); c=${B64:$(( (v & 48) | ((v + 1) & 15) )):1}
check "D8 a respelled signature is still the same, used ID token" 'already used' "$(exchange "${ID3%?}$c" "$HERMES_AT" agent:hermes)"

section "Spending the grant"
T1=$(exchange "$G1" "$HERMES_AT" mock-api read | tok)
echo "   claims: $(decode 2 "$T1" | jq -c '{sub,aud,act,scope,groups,exp_in:(.exp-.iat),giat,anc}')"
S1=$(call "$T1")
check "S1 API accepts it; spending its own grant adds no hop" '200 {"chain":["hermes"]' "$S1"
check "S1a the person is alice's entity" "\"person\":\"$ALICE_ID\"" "$S1"
check "S1b her groups came through from the ID token" '"readers"' "$S1"
check "S2 the API token lives 5 minutes" '300' "$(claim '.exp - .iat' "$T1")"
check "S3a hermes cannot pass to agent-b before alice consents to agent-b" 'never consented to agent-b' "$(exchange "$G1" "$HERMES_AT" agent:agent-b)"
device_login "$B_AT"; GB=$(tok <<<"$GRANT")
check "S3b alice consents to agent-b through the device flow" '"aud":"agent:agent-b"' "$(decode 2 "$GB")"
TB=$(exchange "$G1" "$HERMES_AT" agent:agent-b | tok)
check "S3 a token passed to agent-b is refused by the API" '401 wrong audience' "$(call "$TB")"
sleep 2
TB2=$(exchange "$TB" "$B_AT" mock-api read | tok)
check "S4 agent-b re-trades it; the chain nests" '200 {"chain":["agent-b","hermes"]' "$(call "$TB2")"
check "S5 a later hop never outlives the token it came from" "$(claim .exp "$TB")" "$(claim .exp "$TB2")"
check "S6 agent-b cannot widen scope" 'invalid_scope' "$(exchange "$TB" "$B_AT" mock-api write)"

# Examples for the README, decoded, written to examples.txt. Raw tokens and
# signatures are cut to their first characters.
short() { sed -E 's/(eyJ[A-Za-z0-9_-]{6})[A-Za-z0-9_.-]*/\1.../g; s/("signature": "vault:v[0-9]+:[A-Za-z0-9_-]{8})[A-Za-z0-9_-]*/\1.../'; }
jwt() { echo "== $1"; echo "header:"; decode 1 "$2" | jq .; echo "claims:"; decode 2 "$2" | jq .; echo; }
{
  jwt "ID token, from Vault's OIDC provider after alice signs in to hermes" "$ID1"
  jwt "Actor token, hermes's own identity token" "$HERMES_AT"
  jwt "Grant, hermes's ID token traded at the service" "$G1"
  jwt "API token, the grant traded for mock-api" "$T1"
  jwt "API token after a hand-over, agent-b acting on work from hermes" "$TB2"
  echo "== Token exchange response (grant for mock-api)"
  exchange "$G1" "$HERMES_AT" mock-api read | jq . | short; echo
  echo "== Transit signing: the service sends base64(header.payload), Vault answers"
  vault write -format=json transit/sign/obo key_version=1 hash_algorithm=sha2-256 marshaling_algorithm=jws \
    input="$(printf '%s' "$(cut -d. -f1,2 <<<"$T1")" | base64 -w0)" | jq '{signature: .data.signature, key_version: .data.key_version}' | short; echo
  echo "== Public keys the service serves at /.well-known/jwks.json"
  curl -s $STS/.well-known/jwks.json | jq .
} >examples.txt
check "S6b agent-b cannot reach an API hermes cannot" 'does not reach other-api' "$(exchange "$TB" "$B_AT" other-api)"
check "S6c with its own grant agent-b can" 'access_token' "$(exchange "$GB" "$B_AT" other-api)"
check "S7 agent-b cannot spend hermes's grant" 'issued to another agent' "$(exchange "$G1" "$B_AT" mock-api)"
check "S8 hermes cannot reach an unlisted audience" 'invalid_target' "$(exchange "$G1" "$HERMES_AT" other-api)"
check "S9 hermes cannot ask for write" 'invalid_scope' "$(exchange "$G1" "$HERMES_AT" mock-api write)"
check "S10 missing actor token" 'missing actor_token' "$(exchange "$G1" "" mock-api)"
check "S11 an ID token is not an actor token" 'actor_token' "$(exchange "$G1" "$ID2" mock-api)"
TAMPER="$(cut -d. -f1 <<<"$T1").$(decode 2 "$T1" | jq -c '.act.sub="evil"' | base64 -w0 | tr '/+' '_-' | tr -d =).$(cut -d. -f3 <<<"$T1")"
check "S12 a tampered token is refused" '401' "$(call "$TAMPER")"
check "S13 a raw ID token is refused by the API" '401' "$(call "$(id_token_for "$ALICE" "$HERMES_CLIENT" "$HERMES_SECRET")")"
check "S14 a grant is refused by the API" '401 wrong audience' "$(call "$G1")"

section "Headless agent: device flow"
device_login "$HERMES_AT"
check "H1 polling before approval says pending" 'authorization_pending' "$POLL_PENDING"
check "H2 the consent page names the agent" '<b>hermes</b>' "$CONSENT_PAGE"
check "H3 the service sends the browser to Vault's sign-in" "$VAULT_TLS/ui/vault/identity/oidc/provider/lab/authorize?" "$CONSENT_REDIRECT"
check "H4 with PKCE S256" 'code_challenge_method=S256' "$CONSENT_REDIRECT"
check "H5 the callback approves" 'Approved. You can close this window. 200' "$CALLBACK"
G2=$(tok <<<"$GRANT")
check "H6 the agent's poll returns a grant" '"aud":"agent:hermes"' "$(decode 2 "$G2")"
check "H7 the grant works" '200 {"chain":["hermes"]' "$(call "$(exchange "$G2" "$HERMES_AT" mock-api | tok)")"
check "H8 a device code pays out once" 'unknown device_code' "$(poll "$DEVICE_CODE" "$HERMES_AT")"
check "H9 the callback cannot be replayed" '400' "$(curl -s -o /dev/null -w '%{http_code}' "$CALLBACK_URL")"
check "H10 a user code starts one sign-in only" '404' "$(curl -s -o /dev/null -w '%{http_code}' "$STS/consent?user_code=$USER_CODE")"
START=$(curl -s $STS/device/authorize --data-urlencode actor_token="$HERMES_AT")
check "H11 agent-b cannot poll hermes's device code" 'another agent' "$(poll "$(jq -r .device_code <<<"$START")" "$B_AT")"
VERIFIER=abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGH
CHALLENGE=$(printf %s $VERIFIER | openssl dgst -sha256 -binary | base64 | tr '/+' '_-' | tr -d =)
PCODE=$(curl -s -H "X-Vault-Token: $ALICE" -G $VAULT_TLS/v1/identity/oidc/provider/lab/authorize \
  --data-urlencode client_id="$HERMES_CLIENT" -d scope=openid --data-urlencode redirect_uri=$AGENT_REDIRECT \
  -d response_type=code -d state=s -d nonce=n -d code_challenge="$CHALLENGE" -d code_challenge_method=S256 | jq -r .code)
# A second login, opened in the same browser, with its own cookie.
START2=$(curl -s $STS/device/authorize --data-urlencode actor_token="$HERMES_AT")
UC2=$(jq -r .user_code <<<"$START2")
curl -s -o page2.out -c jar2.out "$STS/consent?user_code=$UC2"
CSRF2=$(grep -o 'name="csrf" value="[^"]*"' page2.out | cut -d'"' -f4)
post_consent() { curl -s -o /dev/null -w '%{http_code}' "$@" $STS/consent; }
check "H13 the approval POST needs the page's cookie" '403' "$(post_consent -d user_code="$UC2" -d csrf="$CSRF2")"
check "H13a a matching cookie and form value from another login do not count" '403' "$(post_consent -b jar.out -d user_code="$UC2" -d csrf="$CSRF")"
check "H13c this login's own cookie and form value do" '302' "$(post_consent -b jar2.out -d user_code="$UC2" -d csrf="$CSRF2")"
check "H14 the consent page cannot be framed" 'x-frame-options: deny' "${CONSENT_HEADERS,,}"
check "H15 the cookie is SameSite=Strict" 'samesite=strict' "${CONSENT_HEADERS,,}"
check "H15a and host-only (__Host- prefix, Path=/)" 'set-cookie: __host-obo_consent=' "${CONSENT_HEADERS,,}"
check "H16 an agent's own Vault login cannot sign in as a person" 'code=null' \
  "code=$(curl -s -H "X-Vault-Token: $HERMES_VT" -G $VAULT_TLS/v1/identity/oidc/provider/lab/authorize \
     --data-urlencode client_id="$HERMES_CLIENT" -d scope=openid --data-urlencode redirect_uri=$AGENT_REDIRECT \
     -d response_type=code -d state=s -d nonce=n | jq -r .code)"
check "H12 Vault refuses a PKCE code redeemed without its verifier" 'invalid' \
  "$(curl -s -u "$HERMES_CLIENT:$HERMES_SECRET" $VAULT_TLS/v1/identity/oidc/provider/lab/token \
     -d grant_type=authorization_code --data-urlencode code="$PCODE" --data-urlencode redirect_uri=$AGENT_REDIRECT)"

section "Revocation"
T2=$(exchange "$G2" "$HERMES_AT" mock-api | tok)
check "R1 live check passes before revocation" '200' "$(call "$T2" '?live=1')"
check "R2 hermes revokes its API token" '200' "$(revoke "$T2" "$HERMES_AT")"
check "R3 the live check now refuses it" '401 token revoked' "$(call "$T2" '?live=1')"
check "R4 a local-only check still accepts it until exp" '200' "$(call "$T2")"
T3=$(exchange "$G2" "$HERMES_AT" mock-api | tok)
check "R5 agent-b cannot revoke hermes's grant" '401' "$(revoke "$G2" "$B_AT")"
check "R6 so the grant still works" 'access_token' "$(exchange "$G2" "$HERMES_AT" mock-api)"
check "R7 hermes revokes the whole grant" '200' "$(revoke "$G2" "$HERMES_AT")"
check "R8 the grant can no longer be spent" 'revoked' "$(exchange "$G2" "$HERMES_AT" mock-api)"
check "R9 tokens already spent from it fail the live check" '401 token revoked' "$(call "$T3" '?live=1')"
MOCK_SVC=$(cat mockapi-identity.out)
TL=$(exchange "$GB" "$B_AT" mock-api | tok)
check "R10a introspection answers the service a token was issued to" '"active":true' "$(introspect "$TL" "$MOCK_SVC")"
check "R10 introspection tells another service nothing" '{"active":false}' "$(introspect "$TL" "$OTHER_SVC")"
check "R11 introspection needs a service token" 'invalid_client' "$(introspect "$TB2" "$HERMES_AT")"

G2b=$(device_login "$HERMES_AT"; tok <<<"$GRANT")
TP=$(exchange "$G2b" "$HERMES_AT" agent:agent-b | tok)
TC=$(exchange "$TP" "$B_AT" mock-api | tok)
check "R11a hermes revokes the token it passed to agent-b" '200' "$(revoke "$TP" "$HERMES_AT")"
check "R11b agent-b's tokens minted from it die too" '401 token revoked' "$(call "$TC" '?live=1')"
TK=$(exchange "$G2b" "$HERMES_AT" agent:agent-b | tok)
vault kv put -mount=obo revoked/agent/agent-b off=1 >/dev/null
check "R11c a turned-off agent cannot trade a token handed to it earlier" 'agent agent-b is turned off' "$(exchange "$TK" "$B_AT" mock-api)"
vault kv metadata delete -mount=obo revoked/agent/agent-b >/dev/null
device_login "$HERMES_AT"; G3=$(tok <<<"$GRANT")
TB3=$(exchange "$G3" "$HERMES_AT" agent:agent-b | tok)
TB4=$(exchange "$TB3" "$B_AT" mock-api | tok)
check "R12 alice may withdraw her own consent" 'created_time' "$(consent_withdraw "$ALICE_ID" hermes)"
check "R13 the grant from that consent stops working, whatever time the record claims" 'consent for hermes withdrawn' "$(exchange "$G3" "$HERMES_AT" mock-api)"
check "R14 and so does agent-b's token that hermes passed on" '401 token revoked' "$(call "$TB4" '?live=1')"
check "R14b (agent-b asked for no scope and got only read)" 'read' "$(claim .scope "$TB4")"
check "R15 the older direct grant is withdrawn too" 'consent for hermes withdrawn' "$(exchange "$G1" "$HERMES_AT" mock-api)"
check "R16 alice cannot write another person's consent" 'permission denied' "$(consent_withdraw "$(cat /proc/sys/kernel/random/uuid)" hermes)"
check "R17 the service cannot write consent records" 'permission denied' \
  "$(VAULT_TOKEN=$(cat "$STS_TOKEN_FILE") vault kv put -mount=obo "revoked/consent/$ALICE_ID/agent-b" revoked_at=1 2>&1 || true)"
sleep 1
device_login "$HERMES_AT"; G4=$(tok <<<"$GRANT")
check "R18 signing in again after withdrawing works" 'access_token' "$(exchange "$G4" "$HERMES_AT" mock-api)"
check "R18a it does not revive the older grant" 'consent for hermes withdrawn' "$(exchange "$G3" "$HERMES_AT" mock-api)"
TH=$(exchange "$G4" "$HERMES_AT" agent:agent-b | tok)
sleep 1
consent_withdraw "$ALICE_ID" agent-b >/dev/null
check "R18c agent-b cannot trade a token handed to it before the withdrawal" 'consent for agent-b withdrawn' "$(exchange "$TH" "$B_AT" mock-api)"
sleep 1
G4b=$(device_login "$HERMES_AT"; tok <<<"$GRANT")
check "R18b withdrawing agent-b holds after a fresh hermes sign-in" 'consent for agent-b withdrawn' "$(exchange "$G4b" "$HERMES_AT" agent:agent-b)"
vault kv put -mount=obo revoked/agent/hermes off=1 >/dev/null
check "R19 turning hermes off stops its grants" 'agent hermes is turned off' "$(exchange "$G4" "$HERMES_AT" mock-api)"
device_login "$HERMES_AT"
check "R20 and stops new sign-ins" 'access_denied' "$GRANT"
# Nomad's log collector lags the task by a moment; look for up to 5 s.
callback_log() { for _ in $(seq 1 25); do nomad alloc logs -stderr "$ALLOC" sts 2>&1 | grep -q "callback: .*$1" && break; sleep 0.2; done; nomad alloc logs -stderr "$ALLOC" sts 2>&1 | grep callback | tail -1; }
check "R20a for that reason" 'agent hermes is turned off' "$(callback_log 'turned off')"
vault kv metadata delete -mount=obo revoked/agent/hermes >/dev/null
device_login "$HERMES_AT"
check "R21 turning it back on allows a new sign-in" 'access_token' "$(exchange "$(tok <<<"$GRANT")" "$HERMES_AT" mock-api)"

section "Vault policy boundaries"
check "P1 hermes cannot mint agent-b's actor token" 'permission denied' "$(VAULT_TOKEN=$HERMES_VT vault read identity/oidc/token/agent-agent-b 2>&1 || true)"
check "P2 hermes cannot sign with Transit" 'permission denied' "$(VAULT_TOKEN=$HERMES_VT vault write transit/sign/obo input=aGk= 2>&1 || true)"
check "P3 hermes cannot read its client secret" 'permission denied' "$(VAULT_TOKEN=$HERMES_VT vault read identity/oidc/client/hermes 2>&1 || true)"
check "P4 the service cannot mint identity tokens" 'permission denied' "$(VAULT_TOKEN=$(cat "$STS_TOKEN_FILE") vault read identity/oidc/token/agent-hermes 2>&1 || true)"
check "P5 the service cannot write the kill switch" 'permission denied' \
  "$(VAULT_TOKEN=$(cat "$STS_TOKEN_FILE") vault kv put -mount=obo revoked/agent/agent-b revoked_at=1 2>&1 || true)"

section "Key rotation"
device_login "$B_AT"; G5=$(tok <<<"$GRANT")
T5=$(exchange "$G5" "$B_AT" mock-api | tok)
vault write -f transit/keys/obo/rotate >/dev/null
sleep 3  # key_cache_seconds is 2
T6=$(exchange "$G5" "$B_AT" mock-api | tok)
check "K1 after rotation new tokens carry kid obo-v2" '"kid":"obo-v2"' "$(decode 1 "$T6")"
check "K2 the API accepts the v2 token" '200' "$(call "$T6")"
check "K3 the API still accepts the v1 token" '200' "$(call "$T5")"

section "may_act: can a Vault scope template name the client?"
# JSON's closing "}}" would end a Vault template, hence "} }".
check "M1 a template can read the person" 'Success' "$(vault write identity/oidc/scope/mayact template='{"may_act": {"sub": {{identity.entity.name}} } }' 2>&1)"
check "M2 a template cannot name the client" 'no value could be found' "$(vault write identity/oidc/scope/mayact template='{"may_act": {"sub": {{identity.client.name}} } }' 2>&1 || true)"
check "M3 nor under another spelling" 'no value could be found' "$(vault write identity/oidc/scope/mayact template='{"may_act": {"sub": {{client.name}} } }' 2>&1 || true)"

echo; echo "passed $PASS, failed $FAIL"
nomad alloc logs -stderr "$ALLOC" sts >sts.log 2>&1 || true
echo "== service log (last 12 lines)"; tail -12 sts.log
[[ $FAIL -eq 0 ]] || exit 1
[[ -z ${KEEP:-} ]] && exit 0

# KEEP=1: leave everything running and walk the headless flow in a real browser.
section "Try it in a browser"
HERMES_AT=$(actor_token "$HERMES_VT" agent-hermes)
start=$(curl -s $STS/device/authorize --data-urlencode actor_token="$HERMES_AT")
DEVICE_CODE=$(jq -r .device_code <<<"$start")
cat <<MSG
The browser must trust the test CA, or you accept its warnings:
  $HERE/tls/ca.pem
1. Open: $(jq -r .verification_uri_complete <<<"$start")
2. Press the button, then sign in to Vault with method Userpass,
   username alice, password pw.
hermes polls every 2 s and prints its tokens once you approve.
MSG
while :; do
  r=$(poll "$DEVICE_CODE" "$HERMES_AT")
  case $(jq -r '.error // "ok"' <<<"$r") in
    authorization_pending|slow_down) sleep 2 ;;
    ok) break ;;
    *) echo "refused: $r"; break ;;
  esac
done
if G=$(jq -er .access_token <<<"$r"); then
  echo "grant:     $(decode 2 "$G" | jq -c '{sub,aud,act,allow}')"
  T=$(exchange "$G" "$HERMES_AT" mock-api | tok)
  echo "API token: $(decode 2 "$T" | jq -c '{sub,aud,act,scope}')"
  echo "mock API:  $(call "$T")"
fi
echo; echo "Still running: Vault UI $VAULT_TLS/ui (root token: root). Ctrl-C stops everything."
while sleep 3600; do :; done
