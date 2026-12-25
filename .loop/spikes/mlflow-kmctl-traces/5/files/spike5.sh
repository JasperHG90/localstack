#!/usr/bin/env bash
# Spike 5 for mlflow-kmctl-traces: with both of the live auth providers
# configured (vault, interactive, and vault-workload), can kmctl's audit create
# its own kmctl-audit experiment on its first run with a Vault identity token,
# find it again on later runs, and land its traces there, while the token stays
# pinned to the kmctl Vault entity and reaches nothing else? No admin, no
# Terraform, no hand step.
#
# Deployed image ghcr.io/jasperhg90/mlflow:v3.18.0-2 (plugin 11.5.0), live auth
# env. "ci" stands in for the jwt-github login and mints ci-mlflow-kmctl, whose
# literal claims are {"email": "kmctl-ci@mlflow.lab", "groups": ["developer"]}.
# The setup step uses curl, as the workflow step will. kmctl's own
# start_tracing() (kmctl main b1da427) sends the spans. With one provider the
# plugin skips the identity check (auth_middleware.py _bearer_identity), so
# both providers must be configured. Exit 0 only when every GATE holds.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
AGENT=${AGENT:-$HERE/agent.py}
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-2
VAULT_IMAGE=hashicorp/vault:2.1.0
WORK=$(mktemp -d)
NET=spike-kt5-$$
VAULT=spike-kt5-vault-$$
MLF=spike-kt5-mlf-$$
cleanup() {
  docker rm -f "$VAULT" "$MLF" >/dev/null 2>&1
  docker network rm "$NET" >/dev/null 2>&1
  docker run --rm -v "$WORK:/w" python:3.12-slim rm -rf /w/venv /w/__pycache__ >/dev/null 2>&1
  rm -rf "$WORK"
}
trap cleanup EXIT
chmod 777 "$WORK"
cp "$AGENT" "$WORK/agent.py"
docker network create "$NET" >/dev/null

docker run -d --name "$VAULT" --network "$NET" \
  -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 \
  "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
ISS="http://$VAULT:8200"
vx write identity/oidc/config issuer="$ISS" >/dev/null 2>&1
vx write identity/oidc/key/identity-tokens allowed_client_ids=mlflow algorithm=RS256 >/dev/null
vx write identity/oidc/role/mlflow-terraform key=identity-tokens client_id=mlflow ttl=900 \
  template='{"email":"terraform@mlflow.lab","groups":["developer"]}' >/dev/null
vx write identity/oidc/role/ci-mlflow-kmctl key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"kmctl-ci@mlflow.lab","groups":["developer"]}' >/dev/null
vx write identity/oidc/role/ci-mlflow-grouponly key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"grouponly@mlflow.lab","groups":["kmctl-ci"]}' >/dev/null
vx write identity/oidc/role/plain-dev key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"dev@mlflow.lab","groups":["developer"]}' >/dev/null
printf 'path "identity/oidc/token/*" { capabilities = ["read"] }\n' | vx policy write mint - >/dev/null
vx auth enable userpass >/dev/null
for u in tf ci intruder dev; do vx write auth/userpass/users/$u password=pw policies=mint >/dev/null; done
login() { vx login -method=userpass -token-only username="$1" password=pw; }
mint() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault read -field=token "identity/oidc/token/$2"; }
entity() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/\1/p' | head -1; }
TF_T=$(login tf); CI_T=$(login ci); INTRUDER_T=$(login intruder); DEV_T=$(login dev)
TF_JWT=$(mint "$TF_T" mlflow-terraform)

cat > "$WORK/providers.json" <<JSON
[
  {"id": "vault", "type": "oidc", "display_name": "Vault", "admin_source": "claims",
   "issuer": "$ISS/v1/identity/oidc/provider/default",
   "discovery_url": "$ISS/v1/identity/oidc/provider/default/.well-known/openid-configuration",
   "client_id": "spike-client", "audience": "spike-client"},
  {"id": "vault-workload", "type": "oidc", "interactive": false,
   "issuer": "$ISS/v1/identity/oidc",
   "discovery_url": "$ISS/v1/identity/oidc/.well-known/openid-configuration",
   "audience": "mlflow"}
]
JSON

docker run -d --name "$MLF" --network "$NET" -v "$WORK:/w" -w /tmp \
  -e MLFLOW_BACKEND_STORE_URI=sqlite:////w/mlflow.db \
  -e OIDC_USERS_DB_URI=sqlite:////w/auth.db \
  -e AUTH_PROVIDERS_FILE=/w/providers.json \
  -e OIDC_SCOPE="openid email groups" -e OIDC_USERNAME_FIELD=email -e OIDC_DISPLAY_NAME_FIELD=email \
  -e OIDC_GROUP_NAME="developer,admin" -e OIDC_ADMIN_GROUP_NAME="developer,admin" \
  -e OIDC_PROVISION_ON_BEARER_AUTH=true \
  -e SECRET_KEY=spike-secret -e TRUSTED_PROXIES=127.0.0.1 \
  -e MLFLOW_CRYPTO_KEK_PASSPHRASE=spike-kek-passphrase \
  --entrypoint bash "$IMAGE" -c \
  "exec mlflow server --app-name oidc-auth --backend-store-uri sqlite:////w/mlflow.db --default-artifact-root /w/artifacts --host 0.0.0.0 --port 5050 --workers 1 --allowed-hosts mlflow.lab,127.0.0.1:5050,$MLF:5050 --cors-allowed-origins https://mlflow.lab > /w/server.log 2>&1" >/dev/null
for i in $(seq 120); do
  docker exec "$MLF" python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5050/health')" >/dev/null 2>&1 && break; sleep 1
done
echo "mlflow up after ${i}s"


cat > "$WORK/otel.py" <<'PY2'
import json, sys
sys.path.insert(0, "/w")
mode = sys.argv[1]
if mode == "agent":
    import agent
    from pydantic_ai import Agent
    from pydantic_ai.models.test import TestModel
    provider = agent.start_tracing()
    r = Agent(TestModel(custom_output_text="ok"), name="kmctl-spike").run_sync("audit this")
    provider.force_flush(); provider.shutdown()
    print(json.dumps({"agent": r.output}))
else:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
    results = []
    class Rec(SpanExporter):
        def __init__(s): s.inner = OTLPSpanExporter()
        def export(s, spans): r = s.inner.export(spans); results.append(r.name); return r
        def shutdown(s): s.inner.shutdown()
    p = TracerProvider(); p.add_span_processor(SimpleSpanProcessor(Rec()))
    with p.get_tracer("spike").start_as_current_span("probe-" + mode): pass
    p.shutdown()
    print(json.dumps({mode: results}))
PY2

CLIENT="docker run --rm --network $NET -v $WORK:/w -v $WORK/venv:/venv python:3.12-slim"
$CLIENT bash -c "python -m venv /venv && /venv/bin/pip -q install 'opentelemetry-exporter-otlp-proto-http>=1.45.2' 'opentelemetry-sdk>=1.45.2' 'pydantic-ai-slim[openai]==2.57.0' 'pyyaml>=6.0.3' 2>&1 | grep -v notice | tail -2" || { echo "pip failed"; exit 2; }
BASE="http://$MLF:5050"
# curl as the workflow step will run it; Host header because --allowed-hosts.
CURL="docker run --rm --network $NET curlimages/curl:8.11.1 -sS -H Host:mlflow.lab"
rest() {  # status-and-body: method path token [json]
  local m=$1 p=$2 t=$3 d=${4:-}
  if [ -n "$d" ]; then $CURL -o - -w '\n%{http_code}' -X "$m" -H "Authorization: Bearer $t" -H 'Content-Type: application/json' -d "$d" "$BASE$p"
  else $CURL -o - -w '\n%{http_code}' -X "$m" -H "Authorization: Bearer $t" "$BASE$p"; fi
}
code() { tail -1; }
body() { sed '$d'; }
# The workflow step: find kmctl-audit, create it if missing, print its id.
ensure_exp() {
  local t=$1 out id
  out=$(rest GET "/api/2.0/mlflow/experiments/get-by-name?experiment_name=kmctl-audit" "$t")
  if [ "$(echo "$out" | tail -1)" = 200 ]; then
    echo "$out" | body | python3 -c 'import json,sys;print(json.load(sys.stdin)["experiment"]["experiment_id"])'; return
  fi
  echo "get-by-name: $(echo "$out" | tail -1)" >&2
  out=$(rest POST /api/2.0/mlflow/experiments/create "$t" '{"name":"kmctl-audit"}')
  echo "create: $(echo "$out" | tail -1)" >&2
  echo "$out" | body | python3 -c 'import json,sys;print(json.load(sys.stdin)["experiment_id"])'
}
ENDPOINT="$BASE/v1/traces"
hdr() { printf 'Authorization=Bearer%%20%s,x-mlflow-experiment-id=%s' "$1" "$2"; }
otel() { $CLIENT env OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="$ENDPOINT" OTEL_EXPORTER_OTLP_HEADERS="$1" /venv/bin/python -I /w/otel.py "$2" 2>&1 | grep -E '^\{|Failed to export' | head -4; }

echo "== someone else (tf entity, terraform@mlflow.lab) owns experiment 'other'"
OTHER=$(rest POST /api/2.0/mlflow/experiments/create "$TF_JWT" '{"name":"other"}' | body | python3 -c 'import json,sys;print(json.load(sys.stdin)["experiment_id"])')
echo "other=$OTHER"

echo "== first CI run: no kmctl-ci user and no kmctl-audit yet"
CI_JWT=$(mint "$CI_T" ci-mlflow-kmctl)
EXP=$(ensure_exp "$CI_JWT"); echo "kmctl-audit=$EXP"
R_AGENT=$(otel "$(hdr "$CI_JWT" "$EXP")" agent); echo "$R_AGENT"
R_OWN=$(otel "$(hdr "$CI_JWT" "$EXP")" own); echo "$R_OWN"
R_OTHER=$(otel "$(hdr "$CI_JWT" "$OTHER")" other); echo "$R_OTHER"
echo "== next run: fresh login, same entity, finds the experiment by name"
CI_T2=$(login ci); CI_JWT2=$(mint "$CI_T2" ci-mlflow-kmctl)
EXP2=$(ensure_exp "$CI_JWT2"); echo "kmctl-audit=$EXP2"
R_NEXT=$(otel "$(hdr "$CI_JWT2" "$EXP2")" next-run); echo "$R_NEXT"
echo "== another Vault entity mints the same role (same claims, different sub)"
INTRUDER_JWT=$(mint "$INTRUDER_T" ci-mlflow-kmctl)
R_INTRUDER=$(otel "$(hdr "$INTRUDER_JWT" "$EXP")" intruder); echo "$R_INTRUDER"
P_INTRUDER=$(rest GET /api/2.0/mlflow/users/current "$INTRUDER_JWT" | code)
echo "== probes with the CI token"
P_CUR=$(rest GET /api/2.0/mlflow/users/current "$CI_JWT" | body | tr -d "\n")
P_GET_OTHER=$(rest GET "/api/2.0/mlflow/experiments/get?experiment_id=$OTHER" "$CI_JWT" | code)
P_GRANT_SELF_OTHER=$(rest POST "/api/2.0/mlflow/permissions/users/kmctl-ci@mlflow.lab/experiments/$OTHER" "$CI_JWT" '{"permission":"EDIT"}' | code)
P_MINT=$(rest POST /api/2.0/mlflow/users/current/tokens "$CI_JWT" '{"name":"x","expiration":"2027-01-01T00:00:00Z"}' | code)
P_ADMIN=$(rest GET /api/2.0/mlflow/users/details "$CI_JWT" | code)
P_GRANT_OWN=$(rest POST "/api/2.0/mlflow/permissions/users/terraform@mlflow.lab/experiments/$EXP" "$CI_JWT" '{"permission":"READ"}' | code)
DEV_JWT=$(mint "$DEV_T" plain-dev)
P_DEV=$(rest GET "/api/2.0/mlflow/experiments/get?experiment_id=$EXP" "$DEV_JWT" | code)
echo "current=$P_CUR"
echo "get other=$P_GET_OTHER grant self on other=$P_GRANT_SELF_OTHER mint=$P_MINT admin=$P_ADMIN grant on own exp=$P_GRANT_OWN dev reads kmctl-audit=$P_DEV intruder current=$P_INTRUDER"
sleep 2
echo "== traces, read from the backend store directly"
TR=$(docker exec "$MLF" python -I -c "
import json, mlflow
mlflow.set_tracking_uri('sqlite:////w/mlflow.db')
print(json.dumps({k: len(mlflow.search_traces(locations=[v], return_type='list')) for k, v in (('exp', '$EXP'), ('other', '$OTHER'))}))" 2>/dev/null | tail -1)
echo "traces=$TR"

export R_OWN R_OTHER R_INTRUDER R_NEXT EXP EXP2 OTHER P_CUR P_GET_OTHER P_GRANT_SELF_OTHER P_MINT P_ADMIN P_GRANT_OWN P_DEV P_INTRUDER TR
python3 - <<'PY2'
import json, os
R = os.environ; fails = []
def gate(n, ok, d=""):
    print(("PASS " if ok else "FAIL ") + "GATE " + n + (f"  [{d}]" if d != "" else ""))
    if not ok: fails.append(n)
cur = json.loads(R["P_CUR"] or "{}"); tr = json.loads(R["TR"] or "{}")
gate("first run creates kmctl-audit with the CI token", R["EXP"].isdigit(), R["EXP"])
gate("next run finds the same experiment by name", R["EXP2"] == R["EXP"], R["EXP2"])
gate("signed in as kmctl-ci@mlflow.lab, non-admin, groups namespaced", cur.get("username") == "kmctl-ci@mlflow.lab" and cur.get("is_admin") is False and [g["group_name"] for g in cur.get("groups", [])] == ["vault-workload:developer"], cur)
gate("first-run export succeeds", "SUCCESS" in R["R_OWN"], R["R_OWN"])
gate("kmctl start_tracing run landed in kmctl-audit", tr.get("exp", 0) >= 3, tr)
gate("next run export succeeds", "SUCCESS" in R["R_NEXT"], R["R_NEXT"])
gate("export to someone else's experiment refused", "FAILURE" in R["R_OTHER"] and tr.get("other") == 0, R["R_OTHER"])
gate("same claims from another Vault entity refused (subject pinned, two providers)", "FAILURE" in R["R_INTRUDER"] and R["P_INTRUDER"] in ("401", "403"), [R["R_INTRUDER"], R["P_INTRUDER"]])
gate("CI token cannot read or grant itself on other, mint tokens or use the admin API",
     R["P_GET_OTHER"] in ("401", "403") and R["P_GRANT_SELF_OTHER"] in ("401", "403") and R["P_MINT"] == "403" and R["P_ADMIN"] in ("401", "403"),
     [R["P_GET_OTHER"], R["P_GRANT_SELF_OTHER"], R["P_MINT"], R["P_ADMIN"]])
gate("another vault-workload developer cannot read kmctl-audit", R["P_DEV"] in ("401", "403"), R["P_DEV"])
print("INFO CI token grants READ on its own experiment to another user:", R["P_GRANT_OWN"])
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed: {fails}")
raise SystemExit(1 if fails else 0)
PY2
rc=$?
echo "== server log"
grep -a -i -E 'v1/traces|denied|refus|subject|Provision|bind' "$WORK/server.log" | tail -20
exit $rc
