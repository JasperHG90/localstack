#!/usr/bin/env bash
# Spike 2 for mlflow-kmctl-traces: can kmctl's audit send traces to MLflow's
# /v1/traces with a short-lived Vault identity token (the vault-workload
# provider, audience mlflow) as an external service account kmctl-ci@mlflow.lab
# that an admin made and granted EDIT on one experiment before any CI run?
#
# Deployed image ghcr.io/jasperhg90/mlflow:v3.18.0-2 (plugin 11.5.0), live auth
# env, no DEFAULT_MLFLOW_PERMISSION. "ci" is a Vault entity standing in for the
# jwt-github login; it mints identity/oidc/token/mlflow-kmctl-ci, whose claims
# are literals, as oidc.tf's mlflow_terraform role does. kmctl's own
# start_tracing() (kmctl main b1da427) sends a PydanticAI run's spans with the
# token as a Bearer header in OTEL_EXPORTER_OTLP_HEADERS.
# Exit 0 only when every GATE holds.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
AGENT=${AGENT:-$HERE/agent.py}
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-2
VAULT_IMAGE=hashicorp/vault:2.1.0
WORK=$(mktemp -d)
NET=spike-kt2-$$
VAULT=spike-kt2-vault-$$
MLF=spike-kt2-mlf-$$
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
vx write identity/oidc/role/mlflow-alice key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"alice@mlflow.lab","groups":["admin"]}' >/dev/null
vx write identity/oidc/role/mlflow-kmctl-ci key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"kmctl-ci@mlflow.lab","groups":["developer"]}' >/dev/null
vx write identity/oidc/role/mlflow-kmctl-ci-short key=identity-tokens client_id=mlflow ttl=20 \
  template='{"email":"kmctl-ci@mlflow.lab","groups":["developer"]}' >/dev/null
printf 'path "identity/oidc/token/*" { capabilities = ["read"] }\n' | vx policy write mint - >/dev/null
vx auth enable userpass >/dev/null
for u in alice ci intruder; do vx write auth/userpass/users/$u password=pw policies=mint >/dev/null; done
login() { vx login -method=userpass -token-only username="$1" password=pw; }
mint() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault read -field=token "identity/oidc/token/$2"; }
entity() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/\1/p' | head -1; }
ALICE_T=$(login alice); CI_T=$(login ci); INTRUDER_T=$(login intruder)
ALICE_JWT=$(mint "$ALICE_T" mlflow-alice)
ALICE_ENTITY=$(entity "$ALICE_T")

cat > "$WORK/providers.json" <<JSON
[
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
# alice is the operator: an admin row, linked to her subject.
docker exec -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" \
  python -I -c "
from mlflow_oidc_auth.store import store
store.create_user('alice@mlflow.lab', 'alice', is_admin=True)
store.user_identity_repo.link('vault-workload', '$ALICE_ENTITY', 'alice@mlflow.lab')
print('seeded admin alice')" 2>&1 | grep seeded

cat > "$WORK/admin.py" <<'PY'
import json, os, sys, urllib.error, urllib.request
BASE = "http://127.0.0.1:5050"
STATE = "/w/state.json"
st = json.load(open(STATE)) if os.path.exists(STATE) else {}
def call(method, path, body=None, auth=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json"); req.add_header("Host", "mlflow.lab")
    if auth: req.add_header("Authorization", auth)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode(); return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw)
        except Exception: return e.code, {"raw": raw[:300]}
A = "Bearer " + os.environ["ALICE_JWT"]
U = "kmctl-ci@mlflow.lab"
out = lambda k, v: print(json.dumps({k: v}))
phase = sys.argv[1]
if phase == "setup":
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "kmctl-audit"}, A); out("create kmctl-audit", [s, b]); st["exp"] = b.get("experiment_id")
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "other"}, A); out("create other", [s, b]); st["other"] = b.get("experiment_id")
    s, b = call("GET", "/api/2.0/mlflow/users/service-account-sources", None, A); out("sources", [s, b])
    s, b = call("POST", "/api/2.0/mlflow/users", {"username": U, "display_name": "kmctl audit CI", "is_service_account": True, "service_account_source": "vault-workload"}, A); out("create external service account", [s, b]); st["sa"] = s
    s, b = call("POST", f"/api/2.0/mlflow/permissions/users/{U}/experiments/{st['exp']}", {"permission": "EDIT"}, A); out("grant EDIT before any CI run", [s, b]); st["grant"] = s
elif phase == "probe":
    T = "Bearer " + os.environ["CI_JWT"]
    st["probe"] = {
        "current user": call("GET", "/api/2.0/mlflow/users/current", None, T),
        "get other experiment": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['other']}", None, T)[0],
        "mint own token": call("POST", "/api/2.0/mlflow/users/current/tokens", {"name": "x", "expiration": "2027-01-01T00:00:00Z"}, T)[0],
        "admin user api": call("GET", "/api/2.0/mlflow/users/details", None, T)[0],
        "grant itself on other": call("POST", f"/api/2.0/mlflow/permissions/users/{U}/experiments/{st['other']}", {"permission": "EDIT"}, T)[0],
        "create experiment": call("POST", "/api/2.0/mlflow/experiments/create", {"name": "sneaky"}, T)[0],
    }
    out("probes", st["probe"])
    s, b = call("GET", "/api/2.0/mlflow/users/details?service=true", None, A); out("service accounts after", [s, b])
elif phase == "traces":
    os.environ["MLFLOW_TRACKING_URI"] = BASE; os.environ["MLFLOW_TRACKING_TOKEN"] = os.environ["ALICE_JWT"]
    import mlflow
    for k in ("exp", "other"):
        ts = mlflow.search_traces(locations=[st[k]], return_type="list")
        st[f"traces_{k}"] = len(ts)
        out(f"traces in {k}", [len(ts), sorted({t.data.spans[0].name for t in ts if t.data.spans})])
json.dump(st, open(STATE, "w"))
PY

cat > "$WORK/otel.py" <<'PY'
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
PY

adm() { docker exec -e ALICE_JWT="$ALICE_JWT" -e CI_JWT="${CI_JWT:-}" -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" python -I /w/admin.py "$1"; }
CLIENT="docker run --rm --network $NET -v $WORK:/w -v $WORK/venv:/venv python:3.12-slim"
$CLIENT bash -c "python -m venv /venv && /venv/bin/pip -q install 'opentelemetry-exporter-otlp-proto-http>=1.45.2' 'opentelemetry-sdk>=1.45.2' 'pydantic-ai-slim[openai]==2.57.0' 'pyyaml>=6.0.3' 2>&1 | grep -v notice | tail -2" || { echo "pip failed"; exit 2; }

echo "== setup (admin alice)"
adm setup
EXP=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['exp'])")
OTHER=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['other'])")
ENDPOINT="http://$MLF:5050/v1/traces"
hdr() { printf 'Authorization=Bearer%%20%s,x-mlflow-experiment-id=%s' "$1" "$2"; }
otel() { $CLIENT env OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="$ENDPOINT" OTEL_EXPORTER_OTLP_HEADERS="$1" /venv/bin/python -I /w/otel.py "$2" 2>&1 | grep -E '^\{|Failed to export' | head -4; }

echo "== CI run: ci mints the token, as the workflow step will"
CI_JWT=$(mint "$CI_T" mlflow-kmctl-ci)
CI_ENTITY=$(entity "$CI_T")
otel "$(hdr "$CI_JWT" "$EXP")" agent
R_OWN=$(otel "$(hdr "$CI_JWT" "$EXP")" own); echo "$R_OWN"
R_OTHER=$(otel "$(hdr "$CI_JWT" "$OTHER")" other); echo "$R_OTHER"
echo "== another Vault entity mints the same role (same email claim, different sub)"
INTRUDER_JWT=$(mint "$INTRUDER_T" mlflow-kmctl-ci)
R_INTRUDER=$(otel "$(hdr "$INTRUDER_JWT" "$EXP")" intruder); echo "$R_INTRUDER"
echo "== a fresh login of the same ci entity (next run)"
CI_T2=$(login ci); CI_JWT2=$(mint "$CI_T2" mlflow-kmctl-ci)
R_NEXT=$(otel "$(hdr "$CI_JWT2" "$EXP")" next-run); echo "$R_NEXT"
echo "== expired token"
SHORT=$(mint "$CI_T" mlflow-kmctl-ci-short); sleep 25
R_EXPIRED=$(otel "$(hdr "$SHORT" "$EXP")" expired); echo "$R_EXPIRED"
sleep 2
echo "== REST probes with the CI token"
CI_JWT="$CI_JWT" adm probe
echo "== traces"
adm traces
echo "ci entity: $CI_ENTITY"

python3 - "$WORK/state.json" <<PY
import json, sys
st = json.load(open(sys.argv[1])); p = st.get("probe", {})
fails = []
def gate(n, ok, d=""):
    print(("PASS " if ok else "FAIL ") + "GATE " + n + (f"  [{d}]" if d != "" else ""))
    if not ok: fails.append(n)
cur = p.get("current user", [0, {}])
gate("admin created external service account kmctl-ci@mlflow.lab (source vault-workload)", st.get("sa") in (200, 201), st.get("sa"))
gate("admin granted EDIT before any CI run", st.get("grant", 999) < 300, st.get("grant"))
gate("bearer export to kmctl-audit succeeds", "SUCCESS" in '''$R_OWN''', '''$R_OWN''')
gate("kmctl start_tracing run landed traces in kmctl-audit", st.get("traces_exp", 0) >= 2, st.get("traces_exp"))
gate("export to an experiment without a grant refused", "FAILURE" in '''$R_OTHER''' and st.get("traces_other") == 0)
gate("same email claim from another Vault entity refused (subject pinned)", "FAILURE" in '''$R_INTRUDER''', '''$R_INTRUDER''')
gate("next run (new login, same entity) succeeds", "SUCCESS" in '''$R_NEXT''', '''$R_NEXT''')
gate("expired token refused", "FAILURE" in '''$R_EXPIRED''', '''$R_EXPIRED''')
gate("signed in as kmctl-ci@mlflow.lab, non-admin", cur[0] == 200 and cur[1].get("username") == "kmctl-ci@mlflow.lab" and cur[1].get("is_admin") is False, cur)
gate("token cannot read other experiment, mint tokens, use admin API or grant itself",
     p.get("get other experiment") in (401, 403) and p.get("mint own token") == 403 and p.get("admin user api") in (401, 403) and p.get("grant itself on other") in (401, 403), p)
print("INFO create experiment with the CI token:", p.get("create experiment"))
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
PY
rc=$?
echo "== server log"
grep -a -i -E 'v1/traces|denied|service account|subject|Provision' "$WORK/server.log" | tail -25
exit $rc
