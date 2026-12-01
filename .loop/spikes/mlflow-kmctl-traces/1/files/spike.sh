#!/usr/bin/env bash
# Spike for mlflow-kmctl-traces: can kmctl's audit send traces to MLflow as a
# non-admin internal service account that can write one experiment and nothing
# else, with no Vault or Terraform change?
#
# Runs the deployed image (ghcr.io/jasperhg90/mlflow:v3.18.0-2, plugin 11.5.0)
# with the live auth env and no DEFAULT_MLFLOW_PERMISSION, as live. Admin alice
# signs in with an interactive bearer (stands in for the operator's browser
# session). kmctl's own start_tracing() from action/agent.py (kmctl main
# b1da427) sends a PydanticAI run's spans, configured only by the two env vars
# the knowledge-audit workflow sets.
# Exit 0 only when every GATE holds.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
AGENT=${AGENT:-$HERE/agent.py}
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-2
VAULT_IMAGE=hashicorp/vault:2.1.0
WORK=$(mktemp -d)
NET=spike-kt-$$
VAULT=spike-kt-vault-$$
MLF=spike-kt-mlf-$$
cleanup() {
  docker rm -f "$VAULT" "$MLF" >/dev/null 2>&1
  docker network rm "$NET" >/dev/null 2>&1
  docker run --rm -v "$WORK:/w" python:3.12-slim rm -rf /w/venv >/dev/null 2>&1
  rm -rf "$WORK"
}
trap cleanup EXIT
chmod 777 "$WORK"
cp "$AGENT" "$WORK/agent.py"
docker network create "$NET" >/dev/null

# ---- issuer for admin alice (interactive provider) --------------------------
docker run -d --name "$VAULT" --network "$NET" \
  -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 \
  "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
ISS="http://$VAULT:8200"
vx write identity/oidc/config issuer="$ISS" >/dev/null
vx write identity/oidc/key/k allowed_client_ids=browser algorithm=RS256 >/dev/null
vx write identity/oidc/role/alice key=k client_id=browser ttl=3600 \
  template='{"email":"alice@mlflow.lab","groups":["admin"]}' >/dev/null
printf 'path "identity/oidc/token/*" { capabilities = ["read"] }\n' | vx policy write mint - >/dev/null
vx auth enable userpass >/dev/null
vx write auth/userpass/users/alice password=pw policies=mint >/dev/null
ALICE_TOKEN=$(vx login -method=userpass -token-only username=alice password=pw)
ALICE_JWT=$(docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$ALICE_TOKEN" "$VAULT" vault read -field=token identity/oidc/token/alice)
ALICE_ENTITY=$(docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$ALICE_TOKEN" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/\1/p' | head -1)

cat > "$WORK/providers.json" <<JSON
[
  {"id": "vault", "type": "oidc", "display_name": "Vault", "admin_source": "claims",
   "issuer": "$ISS/v1/identity/oidc",
   "discovery_url": "$ISS/v1/identity/oidc/.well-known/openid-configuration",
   "client_id": "browser", "audience": "browser"}
]
JSON

docker run -d --name "$MLF" --network "$NET" -v "$WORK:/w" -w /tmp \
  -e MLFLOW_BACKEND_STORE_URI=sqlite:////w/mlflow.db \
  -e OIDC_USERS_DB_URI=sqlite:////w/auth.db \
  -e AUTH_PROVIDERS_FILE=/w/providers.json \
  -e OIDC_SCOPE="openid email groups" -e OIDC_USERNAME_FIELD=email -e OIDC_DISPLAY_NAME_FIELD=email \
  -e OIDC_GROUP_NAME="developer,admin" -e OIDC_ADMIN_GROUP_NAME="developer,admin" \
  -e OIDC_PROVISION_ON_BEARER_AUTH=true \
  -e OIDC_CLIENT_SECRET_VAULT=x -e SECRET_KEY=spike-secret -e TRUSTED_PROXIES=127.0.0.1 \
  -e MLFLOW_CRYPTO_KEK_PASSPHRASE=spike-kek-passphrase \
  --entrypoint bash "$IMAGE" -c \
  "exec mlflow server --app-name oidc-auth --backend-store-uri sqlite:////w/mlflow.db --default-artifact-root /w/artifacts --host 0.0.0.0 --port 5050 --workers 1 --allowed-hosts mlflow.lab,127.0.0.1:5050,$MLF:5050 --cors-allowed-origins https://mlflow.lab > /w/server.log 2>&1" >/dev/null
for i in $(seq 120); do
  docker exec "$MLF" python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5050/health')" >/dev/null 2>&1 && break; sleep 1
done
echo "mlflow up after ${i}s"
# alice is the operator after a browser sign-in: already an admin row, linked
# to her subject. Bearer provisioning alone makes a non-admin.
docker exec -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" \
  python -I -c "
from mlflow_oidc_auth.store import store
store.create_user('alice@mlflow.lab', 'alice', is_admin=True)
store.user_identity_repo.link('vault', '$ALICE_ENTITY', 'alice@mlflow.lab')
print('seeded admin alice')" 2>&1 | grep seeded

# ---- admin side: runs in the MLflow container --------------------------------
cat > "$WORK/admin.py" <<'PY'
import base64, json, os, sys, urllib.error, urllib.request
BASE = "http://127.0.0.1:5050"
ALICE = os.environ["ALICE_JWT"]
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

A = "Bearer " + ALICE
def basic(tok): return "Basic " + base64.b64encode(f"kmctl-ci:{tok}".encode()).decode()
out = lambda k, v: print(json.dumps({k: v}))
phase = sys.argv[1]

if phase == "setup":
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "kmctl-audit"}, A); out("create kmctl-audit", [s, b]); st["exp"] = b.get("experiment_id")
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "other"}, A); out("create other", [s, b]); st["other"] = b.get("experiment_id")
    s, b = call("GET", "/api/2.0/mlflow/users/current", None, A); out("alice current", [s, {k: b.get(k) for k in ("username", "is_admin")}])
    s, b = call("POST", "/api/2.0/mlflow/users", {"username": "kmctl-ci", "display_name": "kmctl audit CI", "is_service_account": True}, A); out("create service account", [s, b])
    s, b = call("GET", "/api/2.0/mlflow/users/details?service=true", None, A); out("service accounts", [s, b])
    s, b = call("POST", "/api/2.0/mlflow/users/kmctl-ci/tokens", {"name": "knowledge-audit", "expiration": "2027-11-30T00:00:00Z"}, A)
    out("issue token", [s, {k: v for k, v in b.items() if k != "token"}]); st["token"] = b.get("token")
elif phase == "grant":
    s, b = call("POST", f"/api/2.0/mlflow/permissions/users/kmctl-ci/experiments/{st['exp']}", {"permission": "EDIT"}, A); out("grant EDIT POST", [s, b])
    if s >= 400:
        s, b = call("PUT", f"/api/2.0/mlflow/permissions/users/kmctl-ci/experiments/{st['exp']}", {"permission": "EDIT"}, A); out("grant EDIT PUT", [s, b])
    st["grant_status"] = s
elif phase == "probe":
    T = basic(st["token"])
    st["probe"] = {
        "get own experiment": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['exp']}", None, T)[0],
        "get other experiment": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['other']}", None, T)[0],
        "create experiment": call("POST", "/api/2.0/mlflow/experiments/create", {"name": "sneaky"}, T)[0],
        "mint own token": call("POST", "/api/2.0/mlflow/users/current/tokens", {"name": "x", "expiration": "2027-01-01T00:00:00Z"}, T)[0],
        "mint via PATCH access-token": call("PATCH", "/api/2.0/mlflow/users/access-token", {}, T)[0],
        "list users (admin api)": call("GET", "/api/2.0/mlflow/users/details", None, T)[0],
        "grant itself on other": call("POST", f"/api/2.0/mlflow/permissions/users/kmctl-ci/experiments/{st['other']}", {"permission": "EDIT"}, T)[0],
    }
    s, b = call("POST", "/api/2.0/mlflow/experiments/search", {"max_results": 100}, T)
    st["probe"]["search sees"] = [s, sorted(e["name"] for e in b.get("experiments", []))]
    out("probes", st["probe"])
elif phase == "traces":
    os.environ["MLFLOW_TRACKING_URI"] = BASE; os.environ["MLFLOW_TRACKING_TOKEN"] = ALICE
    import mlflow
    for k in ("exp", "other"):
        df = mlflow.search_traces(experiment_ids=[st[k]], return_type="list")
        st[f"traces_{k}"] = len(df)
        names = sorted({t.info.trace_metadata.get("mlflow.trace.user", "") + "|" + (t.data.spans[0].name if t.data.spans else "") for t in df})
        out(f"traces in {k}", [len(df), names[:5]])
        if k == "exp" and df:
            t = df[0]; out("first trace spans", sorted({s.name for s in t.data.spans})[:12])
elif phase == "revoke":
    s, b = call("DELETE", "/api/2.0/mlflow/users/kmctl-ci/tokens", None, A); out("revoke all", [s, b])
json.dump(st, open(STATE, "w"))
PY

# ---- kmctl side: a separate container, kmctl's own tracer -------------------
cat > "$WORK/otel.py" <<'PY'
import os, sys, json
sys.path.insert(0, "/w")
mode = sys.argv[1]
if mode == "agent":
    import agent
    from pydantic_ai import Agent
    from pydantic_ai.models.test import TestModel
    provider = agent.start_tracing()
    print(json.dumps({"start_tracing": type(provider).__name__}))
    r = Agent(TestModel(custom_output_text="ok"), name="kmctl-spike").run_sync("audit this")
    print(json.dumps({"agent output": r.output}))
    provider.force_flush(); provider.shutdown()
else:
    # One raw export, so the exporter's own verdict is visible.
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

adm() { docker exec -e ALICE_JWT="$ALICE_JWT" -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" python -I /w/admin.py "$1"; }
CLIENT="docker run --rm --network $NET -v $WORK:/w -v $WORK/venv:/venv python:3.12-slim"
echo "== installing kmctl agent deps in a client container"
$CLIENT bash -c "python -m venv /venv && /venv/bin/pip -q install 'opentelemetry-exporter-otlp-proto-http>=1.45.2' 'opentelemetry-sdk>=1.45.2' 'pydantic-ai-slim[openai]==2.57.0' 'pyyaml>=6.0.3' 2>&1 | tail -2" || { echo "pip failed"; exit 2; }

echo "== setup (alice, interactive bearer)"
adm setup
TOKEN=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['token'] or '')")
EXP=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['exp'])")
OTHER=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['other'])")
B64=$(printf 'kmctl-ci:%s' "$TOKEN" | base64 -w0)
ENDPOINT="http://$MLF:5050/v1/traces"
hdr() { printf 'Authorization=Basic%%20%s,x-mlflow-experiment-id=%s' "$1" "$2"; }
otel() { $CLIENT env OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="$ENDPOINT" OTEL_EXPORTER_OTLP_HEADERS="$1" /venv/bin/python -I /w/otel.py "$2" 2>&1 | grep -E '^\{|Failed to export|rror' | head -5; }

echo "== before the grant (default permission)"
R_PRE=$(otel "$(hdr "$B64" "$EXP")" pre-grant); echo "$R_PRE"
adm grant
echo "== kmctl start_tracing + a PydanticAI run, env exactly as the workflow sets it"
otel "$(hdr "$B64" "$EXP")" agent
R_OWN=$(otel "$(hdr "$B64" "$EXP")" own); echo "$R_OWN"
R_OTHER=$(otel "$(hdr "$B64" "$OTHER")" other); echo "$R_OTHER"
R_NOEXP=$(otel "Authorization=Basic%20$B64" no-experiment-header); echo "$R_NOEXP"
R_WRONG=$(otel "$(hdr "$(printf 'kmctl-ci:wrong' | base64 -w0)" "$EXP")" wrong-token); echo "$R_WRONG"
R_NONE=$(otel "x-mlflow-experiment-id=$EXP" no-auth); echo "$R_NONE"
R_RAWSPACE=$(otel "Authorization=Basic $B64,x-mlflow-experiment-id=$EXP" raw-space); echo "$R_RAWSPACE"
sleep 3
echo "== probes with the token on the REST API"
adm probe
echo "== traces as alice sees them"
adm traces
adm revoke
R_REVOKED=$(otel "$(hdr "$B64" "$EXP")" after-revoke); echo "$R_REVOKED"

python3 - "$WORK/state.json" <<PY
import json, sys
st = json.load(open(sys.argv[1])); p = st.get("probe", {})
fails = []
def gate(n, ok, d=""):
    print(("PASS " if ok else "FAIL ") + "GATE " + n + (f"  [{d}]" if d != "" else ""))
    if not ok: fails.append(n)
gate("admin issued a token for internal service account kmctl-ci", bool(st.get("token")))
gate("default permission refuses the export before any grant", "FAILURE" in '''$R_PRE''', '''$R_PRE''')
gate("grant EDIT on kmctl-audit", st.get("grant_status", 999) < 300, st.get("grant_status"))
gate("export to kmctl-audit succeeds", "SUCCESS" in '''$R_OWN''', '''$R_OWN''')
gate("kmctl start_tracing run landed traces in kmctl-audit", st.get("traces_exp", 0) >= 2, st.get("traces_exp"))
gate("export to an experiment without a grant refused", "FAILURE" in '''$R_OTHER''' and st.get("traces_other") == 0, ['''$R_OTHER''', st.get("traces_other")])
gate("export without x-mlflow-experiment-id refused", "FAILURE" in '''$R_NOEXP''')
gate("wrong token and no auth refused", "FAILURE" in '''$R_WRONG''' and "FAILURE" in '''$R_NONE''')
gate("token cannot read the other experiment", p.get("get other experiment", 0) in (401, 403), p.get("get other experiment"))
gate("token cannot mint a token (either route)", p.get("mint own token") == 403 and p.get("mint via PATCH access-token") == 403)
gate("token cannot use the admin API or grant itself", p.get("list users (admin api)") in (401, 403) and p.get("grant itself on other") in (401, 403))
gate("revoking the tokens stops exports", "FAILURE" in '''$R_REVOKED''', '''$R_REVOKED''')
print("INFO create experiment with token:", p.get("create experiment"), " search sees:", p.get("search sees"), " raw-space header:", '''$R_RAWSPACE''')
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
PY
rc=$?
echo "== server log: auth decisions on /v1/traces and tokens"
grep -a -i -E 'v1/traces|token|denied|service account' "$WORK/server.log" | grep -v -i 'GET /health' | tail -30
exit $rc
