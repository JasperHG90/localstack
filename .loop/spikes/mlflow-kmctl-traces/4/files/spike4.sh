#!/usr/bin/env bash
# Spike 4 for mlflow-kmctl-traces: can Terraform, as the non-admin MLflow user
# terraform@mlflow.lab, create the kmctl-audit experiment and grant a group
# EDIT on it before anyone in that group has signed in, so that kmctl's audit,
# signing in for the first time with a Vault identity token that carries the
# group, gets in by bearer provisioning and lands its traces, with no admin and
# no hand step?
#
# Deployed image ghcr.io/jasperhg90/mlflow:v3.18.0-2 (plugin 11.5.0), live auth
# env. "tf" stands in for Terraform's userpass entity and mints
# mlflow-terraform as oidc.tf does. "ci" stands in for the jwt-github login and
# mints ci-mlflow-kmctl, whose literal claims carry developer (the sign-in gate,
# OIDC_GROUP_NAME) and kmctl-ci. The plugin stores a vault-workload claim
# as vault-workload:<group>. kmctl's own start_tracing() (kmctl main b1da427)
# sends the spans. Exit 0 only when every GATE holds.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
AGENT=${AGENT:-$HERE/agent.py}
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-2
VAULT_IMAGE=hashicorp/vault:2.1.0
WORK=$(mktemp -d)
NET=spike-kt4-$$
VAULT=spike-kt4-vault-$$
MLF=spike-kt4-mlf-$$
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
  template='{"email":"kmctl-ci@mlflow.lab","groups":["developer","kmctl-ci"]}' >/dev/null
vx write identity/oidc/role/ci-mlflow-grouponly key=identity-tokens client_id=mlflow ttl=3600 \
  template='{"email":"grouponly@mlflow.lab","groups":["kmctl-ci"]}' >/dev/null
vx write identity/oidc/role/kmctl-ci-seed key=identity-tokens client_id=mlflow ttl=300 \
  template='{"email":"kmctl-ci-seed@mlflow.lab","groups":["developer","kmctl-ci"]}' >/dev/null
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
SEED_JWT=$(mint "$TF_T" kmctl-ci-seed)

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


cat > "$WORK/api.py" <<'PY2'
import json, os, sys, urllib.error, urllib.request
BASE = "http://127.0.0.1:5050"
STATE = "/w/state.json"
st = json.load(open(STATE)) if os.path.exists(STATE) else {}
def call(method, path, body=None, tok=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json"); req.add_header("Host", "mlflow.lab")
    if tok: req.add_header("Authorization", "Bearer " + tok)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode(); return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw)
        except Exception: return e.code, {"raw": raw[:300]}
out = lambda k, v: print(json.dumps({k: v}))
E = os.environ.get
G = "vault-workload:kmctl-ci"
phase = sys.argv[1]
if phase == "terraform":
    T = E("TF_JWT")
    s, b = call("GET", "/api/2.0/mlflow/users/current", None, T); out("tf current user", [s, b]); st["tf_user"] = [s, b]
    if E("SEED") == "1":
        s, b = call("GET", "/api/2.0/mlflow/users/current", None, E("SEED_JWT")); out("seed sign-in", [s, b]); st["seed"] = [s, b]
        s, b = call("GET", "/api/2.0/mlflow/users/current", None, E("SEED_JWT")); st["seed_again"] = s
        st["seed_probe"] = {
            "seed get kmctl-audit before grant": None,
        }
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "kmctl-audit"}, T); out("tf create kmctl-audit", [s, b]); st["exp"] = b.get("experiment_id"); st["tf_create"] = s
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "kmctl-audit"}, T); out("tf create again", [s, b]); st["tf_create_again"] = [s, b.get("error_code")]
    s, b = call("GET", "/api/2.0/mlflow/experiments/get-by-name?experiment_name=kmctl-audit", None, T); out("tf get-by-name", s); st["tf_get_by_name"] = s
    s, b = call("POST", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['exp']}", {"permission": "EDIT"}, T); out("tf grant group EDIT", [s, b]); st["grant"] = s
    s, b = call("POST", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['exp']}", {"permission": "EDIT"}, T); out("tf grant again", [s, b]); st["grant_again"] = s
    s, b = call("PATCH", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['exp']}", {"permission": "EDIT"}, T); out("tf patch grant", [s, b]); st["grant_patch"] = s
    s, b = call("GET", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['exp']}", None, T); out("tf read grant", [s, b]); st["grant_read"] = [s, b]
    s, b = call("GET", f"/api/2.0/mlflow/permissions/groups/{G}/experiments", None, T); out("tf list group experiments", [s, b]); st["grant_list"] = [s, b]
    s, b = call("POST", "/api/2.0/mlflow/permissions/users/kmctl-ci@mlflow.lab/experiments/" + st["exp"], {"permission": "EDIT"}, T); out("INFO tf grant user that does not exist yet", [s, b])
    s, b = call("POST", "/api/2.0/mlflow/experiments/create", {"name": "other"}, T); st["other"] = b.get("experiment_id")
    if E("SEED") == "1":
        st["seed_probe"] = {
            "seed get kmctl-audit": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['exp']}", None, E("SEED_JWT"))[0],
            "seed get other": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['other']}", None, E("SEED_JWT"))[0],
            "seed grant group on other": call("POST", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['other']}", {"permission": "EDIT"}, E("SEED_JWT"))[0],
        }
        out("seed probes", st["seed_probe"])
elif phase == "probe":
    T = E("CI_JWT")
    cur = call("GET", "/api/2.0/mlflow/users/current", None, T)
    st["probe"] = {
        "current user": cur,
        "get kmctl-audit": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['exp']}", None, T)[0],
        "get other experiment": call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['other']}", None, T)[0],
        "grant itself on other": call("POST", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['other']}", {"permission": "EDIT"}, T)[0],
        "raise own grant to MANAGE": call("PATCH", f"/api/2.0/mlflow/permissions/groups/{G}/experiments/{st['exp']}", {"permission": "MANAGE"}, T)[0],
        "delete kmctl-audit": call("POST", "/api/2.0/mlflow/experiments/delete", {"experiment_id": st["exp"]}, T)[0],
    }
    out("probes", st["probe"])
    st["dev_get"] = call("GET", f"/api/2.0/mlflow/experiments/get?experiment_id={st['exp']}", None, E("DEV_JWT"))[0]
    out("another vault-workload developer reads kmctl-audit", st["dev_get"])
    st["grouponly"] = call("GET", "/api/2.0/mlflow/users/current", None, E("GO_JWT"))[0]
    out("INFO token with only kmctl-ci signs in", st["grouponly"])
elif phase == "groups":
    from mlflow_oidc_auth.store import store
    for u in ("kmctl-ci@mlflow.lab", "terraform@mlflow.lab", "dev@mlflow.lab"):
        try:
            g = sorted(store.get_groups_for_user(u))
        except Exception as e:
            g = repr(e)[:160]
        out(f"groups of {u}", g); st.setdefault("groups", {})[u] = g
elif phase == "traces":
    os.environ["MLFLOW_TRACKING_URI"] = BASE; os.environ["MLFLOW_TRACKING_TOKEN"] = E("TF_JWT")
    import mlflow
    for k in ("exp", "other"):
        ts = mlflow.search_traces(locations=[st[k]], return_type="list")
        st[f"traces_{k}"] = len(ts)
        out(f"traces in {k}", [len(ts), sorted({t.data.spans[0].name for t in ts if t.data.spans})])
json.dump(st, open(STATE, "w"))
PY2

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

api() { docker exec -e SEED="${SEED:-0}" -e TF_JWT="$TF_JWT" -e SEED_JWT="$SEED_JWT" -e CI_JWT="${CI_JWT:-}" -e DEV_JWT="${DEV_JWT:-}" -e GO_JWT="${GO_JWT:-}" -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" python -I /w/api.py "$1"; }
CLIENT="docker run --rm --network $NET -v $WORK:/w -v $WORK/venv:/venv python:3.12-slim"
$CLIENT bash -c "python -m venv /venv && /venv/bin/pip -q install 'opentelemetry-exporter-otlp-proto-http>=1.45.2' 'opentelemetry-sdk>=1.45.2' 'pydantic-ai-slim[openai]==2.57.0' 'pyyaml>=6.0.3' 2>&1 | grep -v notice | tail -2" || { echo "pip failed"; exit 2; }

echo "== Terraform (non-admin terraform@mlflow.lab) sets up, before kmctl ever signs in (SEED=${SEED:-0})"
export SEED=${SEED:-0}
api terraform
EXP=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['exp'])")
OTHER=$(python3 -c "import json;print(json.load(open('$WORK/state.json'))['other'])")
ENDPOINT="http://$MLF:5050/v1/traces"
hdr() { printf 'Authorization=Bearer%%20%s,x-mlflow-experiment-id=%s' "$1" "$2"; }
otel() { $CLIENT env OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="$ENDPOINT" OTEL_EXPORTER_OTLP_HEADERS="$1" /venv/bin/python -I /w/otel.py "$2" 2>&1 | grep -E '^\{|Failed to export' | head -4; }

echo "== first CI run: kmctl-ci@mlflow.lab does not exist until this request"
CI_JWT=$(mint "$CI_T" ci-mlflow-kmctl)
R_AGENT=$(otel "$(hdr "$CI_JWT" "$EXP")" agent); echo "$R_AGENT"
R_OWN=$(otel "$(hdr "$CI_JWT" "$EXP")" own); echo "$R_OWN"
R_OTHER=$(otel "$(hdr "$CI_JWT" "$OTHER")" other); echo "$R_OTHER"
echo "== another Vault entity mints the same role (same claims, different sub)"
INTRUDER_JWT=$(mint "$INTRUDER_T" ci-mlflow-kmctl)
R_INTRUDER=$(otel "$(hdr "$INTRUDER_JWT" "$EXP")" intruder); echo "$R_INTRUDER"
echo "== next run: fresh login, same entity"
CI_T2=$(login ci); CI_JWT2=$(mint "$CI_T2" ci-mlflow-kmctl)
R_NEXT=$(otel "$(hdr "$CI_JWT2" "$EXP")" next-run); echo "$R_NEXT"
echo "== probes"
DEV_JWT=$(mint "$DEV_T" plain-dev)
GO_JWT=$(mint "$DEV_T" ci-mlflow-grouponly)
CI_JWT="$CI_JWT" DEV_JWT="$DEV_JWT" GO_JWT="$GO_JWT" api probe
api groups
sleep 2
api traces

export R_OWN R_OTHER R_INTRUDER R_NEXT
python3 - "$WORK/state.json" <<'PY2'
import json, os, sys
st = json.load(open(sys.argv[1])); p = st.get("probe", {})
R = os.environ
fails = []
def gate(n, ok, d=""):
    print(("PASS " if ok else "FAIL ") + "GATE " + n + (f"  [{d}]" if d != "" else ""))
    if not ok: fails.append(n)
tfu = st.get("tf_user", [0, {}]); cur = p.get("current user", [0, {}])
gate("terraform@mlflow.lab is provisioned non-admin", tfu[0] == 200 and tfu[1].get("is_admin") is False, tfu)
gate("Terraform creates kmctl-audit", st.get("tf_create") == 200, st.get("tf_create"))
gate("Terraform grants vault-workload:kmctl-ci EDIT before any member exists", st.get("grant", 999) < 300, st.get("grant"))
gate("the grant reads back as EDIT", "EDIT" in json.dumps(st.get("grant_read")) or "EDIT" in json.dumps(st.get("grant_list")), [st.get("grant_read"), st.get("grant_list")])
gate("kmctl's first run provisions kmctl-ci@mlflow.lab, non-admin", cur[0] == 200 and cur[1].get("username") == "kmctl-ci@mlflow.lab" and cur[1].get("is_admin") is False, cur)
gate("kmctl-ci@mlflow.lab is in vault-workload:kmctl-ci", "vault-workload:kmctl-ci" in json.dumps(st.get("groups", {}).get("kmctl-ci@mlflow.lab")), st.get("groups"))
gate("first-run export to kmctl-audit succeeds", "SUCCESS" in R["R_OWN"], R["R_OWN"])
gate("kmctl start_tracing run landed in kmctl-audit", st.get("traces_exp", 0) >= 2, st.get("traces_exp"))
gate("export to an experiment without a grant refused", "FAILURE" in R["R_OTHER"] and st.get("traces_other") == 0, R["R_OTHER"])
gate("same claims from another Vault entity refused (subject pinned)", "FAILURE" in R["R_INTRUDER"], R["R_INTRUDER"])
gate("next run (new login, same entity) succeeds", "SUCCESS" in R["R_NEXT"], R["R_NEXT"])
gate("CI token cannot read other, grant itself, raise its grant or delete kmctl-audit",
     p.get("get other experiment") in (401, 403) and p.get("grant itself on other") in (401, 403) and p.get("raise own grant to MANAGE") in (401, 403) and p.get("delete kmctl-audit") in (401, 403), p)
gate("another vault-workload developer cannot read kmctl-audit", st.get("dev_get") in (401, 403), st.get("dev_get"))
print("INFO create again:", st.get("tf_create_again"), " get-by-name:", st.get("tf_get_by_name"), " grant again:", st.get("grant_again"), " patch:", st.get("grant_patch"))
print("INFO seed:", st.get("seed"), st.get("seed_again"), st.get("seed_probe"))
print("INFO token with only kmctl-ci (no developer) signs in:", st.get("grouponly"))
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
PY2
rc=$?
echo "== server log"
grep -a -i -E 'v1/traces|denied|subject|Provision|group' "$WORK/server.log" | tail -25
exit $rc
