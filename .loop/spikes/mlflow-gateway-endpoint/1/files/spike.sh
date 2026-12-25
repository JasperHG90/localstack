#!/usr/bin/env bash
# Spike for mlflow-gateway-endpoint R1: does a narrow mlflow-oidc-auth patch let
# MLflow's own job workers (UI judge scorer job, Detect Issues job) call the
# in-server gateway, while every outside request without the internal token
# is still refused?
#
# The patch (oidc-internal-gateway-token.patch, beside this script) makes the
# plugin honor MLflow's _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN as a Basic password
# on /gateway/ routes only, the way MLflow's basic-auth app does. The server
# env carries the token and MLFLOW_TRACKING_USERNAME/PASSWORD so job workers
# send it (MLflow sets those only for --app-name basic-auth).
#
# Two phases, same config, only the plugin file differs:
#   before: ghcr.io/jasperhg90/mlflow:v3.18.0-1 as built
#   after:  the same image with the patch applied
# Exit 0 only when "before" fails the job calls with 401, "after" reaches the
# fake upstream with 200 for both jobs, and every outside probe gets 401 in both.
set -uo pipefail
HERE=/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw
PATCH=$HERE/oidc-internal-gateway-token.patch
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-1
VAULT_IMAGE=hashicorp/vault:2.1.0
PLUGIN_FILE=/usr/local/lib/python3.11/site-packages/mlflow_oidc_auth/middleware/auth_middleware.py
WORK=$(mktemp -d)
NET=spike-gw-$$
VAULT=spike-gw-vault-$$
PATCHED=spike-gw-patched:$$
cleanup() {
  docker rm -f "$VAULT" spike-gw-mlf-before-$$ spike-gw-mlf-after-$$ >/dev/null 2>&1
  docker network rm "$NET" >/dev/null 2>&1
  docker rmi "$PATCHED" >/dev/null 2>&1
  rm -rf "$WORK"
}
trap cleanup EXIT
chmod 777 "$WORK"
docker network create "$NET" >/dev/null

# ---- the patched image: apply the unified diff to the installed file ---------
mkdir -p "$WORK/build/a/mlflow_oidc_auth/middleware"
docker run --rm --entrypoint cat "$IMAGE" "$PLUGIN_FILE" > "$WORK/build/a/mlflow_oidc_auth/middleware/auth_middleware.py"
( cd "$WORK/build/a" && patch -p1 --no-backup-if-mismatch < "$PATCH" ) || { echo "patch did not apply"; exit 2; }
cp "$WORK/build/a/mlflow_oidc_auth/middleware/auth_middleware.py" "$WORK/build/auth_middleware.py"
printf 'FROM %s\nCOPY auth_middleware.py %s\nRUN python -I -c "import mlflow_oidc_auth.middleware.auth_middleware as m; assert m._internal_gateway_user"\n' \
  "$IMAGE" "$PLUGIN_FILE" > "$WORK/build/Dockerfile"
docker build -q -t "$PATCHED" "$WORK/build" >/dev/null || { echo "patched image build failed"; exit 2; }
echo "patched image built"

# ---- a local OIDC issuer for alice's bearer (dev Vault, as in mlflow-bifrost/3)
docker run -d --name "$VAULT" --network "$NET" --platform linux/arm64 \
  -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 \
  "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
ISS="http://$VAULT:8200"
vx write -f identity/oidc/config issuer="$ISS" >/dev/null 2>&1
vx write identity/oidc/key/mlflow allowed_client_ids=mlflow algorithm=RS256 >/dev/null
vx write identity/oidc/role/mlflow-alice key=mlflow client_id=mlflow ttl=1800 \
  template='{"email":"alice@mlflow.lab","groups":["admin"]}' >/dev/null
printf 'path "identity/oidc/token/*" { capabilities = ["read"] }\n' | vx policy write mint - >/dev/null
vx auth enable userpass >/dev/null
vx write auth/userpass/users/alice password=pw policies=mint >/dev/null
ALICE_TOKEN=$(vx login -method=userpass -token-only username=alice password=pw)
ALICE_JWT=$(docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$ALICE_TOKEN" "$VAULT" vault read -field=token identity/oidc/token/mlflow-alice)
ALICE_ENTITY=$(docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$ALICE_TOKEN" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/\1/p' | head -1)

cat > "$WORK/providers.json" <<JSON
[
  {"id": "vault", "type": "oidc", "display_name": "Vault",
   "issuer": "$ISS/v1/identity/oidc/provider/lab",
   "discovery_url": "$ISS/v1/identity/oidc/provider/lab/.well-known/openid-configuration",
   "client_id": "browser-client", "audience": "browser-client"},
  {"id": "vault-workload", "type": "oidc", "interactive": false,
   "issuer": "$ISS/v1/identity/oidc",
   "discovery_url": "$ISS/v1/identity/oidc/.well-known/openid-configuration",
   "audience": "mlflow"}
]
JSON
vx write identity/oidc/provider/lab allowed_client_ids=browser-client >/dev/null 2>&1

# ---- fake OpenAI-compatible upstream standing in for Bifrost ----------------
cat > "$WORK/fake.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG = sys.argv[2]
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            model = json.loads(body).get("model")
        except Exception:
            model = None
        with open(LOG, "a") as f:
            f.write(json.dumps({"path": self.path, "auth": self.headers.get("Authorization"),
                                "x_mlflow_auth": self.headers.get("X-MLflow-Authorization"), "model": model}) + "\n")
        content = json.dumps({"result": True, "rationale": "ok", "issues": []})
        resp = {"id": "x", "object": "chat.completion", "created": 0, "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        out = json.dumps(resp).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY

# ---- the client: what the UI and an outsider send ---------------------------
cat > "$WORK/client.py" <<'PY'
import base64, json, os, re, sys, time, urllib.error, urllib.request

PHASE = os.environ["PHASE"]
BASE = "http://127.0.0.1:5050"
ALICE = os.environ["ALICE_JWT"]
TOKEN = os.environ["_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN"]
UP = f"/w/upstream-{PHASE}.jsonl"
LOG = f"/w/server-{PHASE}.log"
res = {"phase": PHASE}


def call(method, path, body=None, headers=None, host="mlflow.lab"):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Host", host)  # what HAProxy forwards; --allowed-hosts names it
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:300]}


def bearer(t):
    return {"Authorization": f"Bearer {t}"}


def basic(u, p):
    return "Basic " + base64.b64encode(f"{u}:{p}".encode()).decode()


def upstream_count():
    return open(UP).read().count("\n") if os.path.exists(UP) else 0


def log_size():
    return os.path.getsize(LOG)


def gateway_statuses(since):
    with open(LOG, "rb") as f:
        f.seek(since)
        text = f.read().decode("utf-8", "replace")
    return [int(s) for s in re.findall(r'"POST /gateway/mlflow/v1/chat/completions HTTP/1.1" (\d{3})', text)]


def wait_job(job_id, limit=120):
    for _ in range(limit):
        s, b = call("GET", f"/ajax-api/3.0/mlflow/jobs/{job_id}", headers=bearer(ALICE))
        st = b.get("status")
        if st in ("SUCCEEDED", "FAILED", "TIMEOUT", "CANCELED"):
            return st, b
        time.sleep(1)
    return "WAITING", b


# --- gateway objects over REST, endpoint `bifrost` at the fake upstream ---------
s, b = call("POST", "/api/3.0/mlflow/gateway/secrets/create",
            {"secret_name": "bifrost", "secret_value": {"api_key": "sk-mlflow-vk"}, "provider": "openai",
             "auth_config": {"api_base": "http://127.0.0.1:9999/v1"}}, bearer(ALICE))
sid = b.get("secret", {}).get("secret_id")
s2, b = call("POST", "/api/3.0/mlflow/gateway/model-definitions/create",
             {"name": "bifrost-gpt5mini", "secret_id": sid, "provider": "openai", "model_name": "gpt-5-mini"}, bearer(ALICE))
mid = b.get("model_definition", {}).get("model_definition_id")
s3, b = call("POST", "/api/3.0/mlflow/gateway/endpoints/create",
             {"name": "bifrost", "model_configs": [{"model_definition_id": mid, "linkage_type": "PRIMARY", "weight": 1}]},
             bearer(ALICE))
res["create secret/model-def/endpoint"] = [s, s2, s3]

# --- a trace to judge --------------------------------------------------------------
os.environ["MLFLOW_TRACKING_URI"] = BASE
os.environ["MLFLOW_TRACKING_TOKEN"] = ALICE
os.environ.pop("MLFLOW_TRACKING_USERNAME", None)
os.environ.pop("MLFLOW_TRACKING_PASSWORD", None)
import mlflow  # noqa: E402
from mlflow.genai.judges import make_judge  # noqa: E402

exp = mlflow.set_experiment("spike")
with mlflow.start_span(name="agent") as sp:
    sp.set_inputs({"q": "2+2"})
    sp.set_outputs({"a": "5"})
time.sleep(3)
tid = sp.trace_id

# --- (a) a judge run the way the UI runs one: POST scorer/invoke, model gateway:/bifrost
judge = make_judge(name="spike_judge", instructions="Is {{ outputs }} a correct answer to {{ inputs }}?",
                   model="gateway:/bifrost", feedback_value_type=bool)
up0, log0 = upstream_count(), log_size()
s, b = call("POST", "/ajax-api/3.0/mlflow/scorer/invoke",
            {"experiment_id": exp.experiment_id, "serialized_scorer": json.dumps(judge.model_dump()),
             "trace_ids": [tid], "log_assessments": True}, bearer(ALICE))
jobs = b.get("jobs", [])
jst, jb = wait_job(jobs[0]["job_id"]) if jobs else ("NO JOB", b)
time.sleep(1)
res["judge"] = {"invoke": s, "job": jst, "upstream_calls": upstream_count() - up0,
                "job_gateway_status": gateway_statuses(log0),
                "result": json.dumps(jb.get("result"))[:300]}

# --- (b) Detect Issues on endpoint_name bifrost -------------------------------------
up0, log0 = upstream_count(), log_size()
s, b = call("POST", "/ajax-api/3.0/mlflow/issues/invoke",
            {"experiment_id": exp.experiment_id, "trace_ids": [tid], "categories": ["correctness"],
             "provider": "openai", "endpoint_name": "bifrost"}, bearer(ALICE))
dst, db = wait_job(b["job_id"]) if "job_id" in b else ("NO JOB", b)
run_status = None
if b.get("run_id"):
    _, rb = call("GET", f"/api/2.0/mlflow/runs/get?run_id={b['run_id']}", headers=bearer(ALICE))
    run_status = rb.get("run", {}).get("info", {}).get("status")
time.sleep(1)
res["detect_issues"] = {"invoke": s, "job": dst, "run": run_status, "upstream_calls": upstream_count() - up0,
                        "job_gateway_status": gateway_statuses(log0),
                        "error": json.dumps(db.get("result"))[:300] if dst != "SUCCEEDED" else None}

# --- (c) outside requests to the gateway -----------------------------------------------
chat = {"model": "bifrost", "messages": [{"role": "user", "content": "hi"}]}
G = "/gateway/mlflow/v1/chat/completions"
probes = {
    "no credential": call("POST", G, chat)[0],
    "forged X-Forwarded-For/X-Real-IP 127.0.0.1": call("POST", G, chat, {"X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1", "Forwarded": "for=127.0.0.1"})[0],
    "Basic mlflow-internal:wrong": call("POST", G, chat, {"Authorization": basic("mlflow-internal", "wrong")})[0],
    "X-MLflow-Authorization mlflow-internal:wrong": call("POST", G, chat, {"X-MLflow-Authorization": basic("mlflow-internal", "wrong")})[0],
    "Basic mlflow-internal:token[:-1]": call("POST", G, chat, {"Authorization": basic("mlflow-internal", TOKEN[:-1])})[0],
    "right token on a non-gateway path": call("GET", "/api/2.0/mlflow/experiments/search?max_results=1",
                                              headers={"Authorization": basic("mlflow-internal", TOKEN)})[0],
    "right token, unknown user": call("POST", G, chat, {"Authorization": basic("nobody", TOKEN)})[0],
}
res["outside"] = probes
res["right token on gateway"] = call("POST", G, chat, {"Authorization": basic("mlflow-internal", TOKEN)})[0]
print(json.dumps(res, indent=1))
json.dump(res, open(f"/w/result-{PHASE}.json", "w"))
PY

TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
run_phase() {
  local phase=$1 image=$2 name=spike-gw-mlf-$1-$$
  # Production args (services/mlflow.hcl) plus two changes the plan needs:
  # 127.0.0.1:5050 in --allowed-hosts and MLFLOW_GATEWAY_URI pointing at it,
  # because the job's default gateway URI is http://0.0.0.0:5050.
  docker run -d --name "$name" --network "$NET" --platform linux/arm64 -v "$WORK:/w" -w /tmp \
    -e MLFLOW_BACKEND_STORE_URI=sqlite:////w/mlflow-$phase.db \
    -e OIDC_USERS_DB_URI=sqlite:////w/auth-$phase.db \
    -e AUTH_PROVIDERS_FILE=/w/providers.json \
    -e OIDC_SCOPE="openid email groups" -e OIDC_USERNAME_FIELD=email -e OIDC_DISPLAY_NAME_FIELD=email \
    -e OIDC_GROUP_NAME="developer,admin" -e OIDC_ADMIN_GROUP_NAME="developer,admin" \
    -e OIDC_CLIENT_SECRET_VAULT=x -e SECRET_KEY=spike-secret -e TRUSTED_PROXIES=127.0.0.1 \
    -e MLFLOW_CRYPTO_KEK_PASSPHRASE=spike-kek-passphrase \
    -e MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES=http,https \
    -e MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS=true \
    -e MLFLOW_GATEWAY_URI=http://127.0.0.1:5050 \
    -e _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN="$TOKEN" \
    -e MLFLOW_TRACKING_USERNAME=mlflow-internal -e MLFLOW_TRACKING_PASSWORD="$TOKEN" \
    --entrypoint bash "$image" -c \
    "python -I /w/fake.py 9999 /w/upstream-$phase.jsonl & exec mlflow server --app-name oidc-auth --backend-store-uri sqlite:////w/mlflow-$phase.db --host 0.0.0.0 --port 5050 --workers 1 --allowed-hosts mlflow.lab,127.0.0.1:5050 --cors-allowed-origins https://mlflow.lab > /w/server-$phase.log 2>&1" >/dev/null
  for i in $(seq 120); do
    docker exec "$name" python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5050/health')" >/dev/null 2>&1 && break; sleep 1
  done
  echo "== phase $phase: mlflow up after ${i}s"
  # alice: the operator, admin, as a browser sign-in leaves her. mlflow-internal:
  # the identity job workers name; admin so it may use any gateway endpoint.
  docker exec -e OIDC_USERS_DB_URI=sqlite:////w/auth-$phase.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$name" \
    python -I -c "
from mlflow_oidc_auth.store import store
store.create_user('alice@mlflow.lab', 'alice', is_admin=True)
store.user_identity_repo.link('vault-workload', '$ALICE_ENTITY', 'alice@mlflow.lab')
store.create_user('mlflow-internal', 'mlflow-internal', is_admin=True)
print('seeded alice and mlflow-internal')" 2>&1 | grep seeded
  docker exec -e PHASE="$phase" -e ALICE_JWT="$ALICE_JWT" "$name" python -I /w/client.py
  echo "-- upstream requests ($phase)"; cat "$WORK/upstream-$phase.jsonl" 2>/dev/null
  echo "-- server log: gateway calls and auth failures ($phase)"
  grep -a -E 'gateway/mlflow/v1/chat/completions|Authentication failed|ChatCompletionError' "$WORK/server-$phase.log" | tail -25
  docker rm -f "$name" >/dev/null
}

# What production's args alone would do to the job's default gateway URI.
docker run --rm --entrypoint python "$IMAGE" -I -c "
from mlflow.server.security_utils import is_allowed_host_header as ok
print('production --allowed-hosts admits Host 0.0.0.0:5050 (job default gateway URI):', ok(['mlflow.lab'], '0.0.0.0:5050'))"

run_phase before "$IMAGE"
run_phase after "$PATCHED"

python3 - "$WORK" "$TOKEN" <<'PY'
import base64, json, sys
w, token = sys.argv[1], sys.argv[2]
b, a = (json.load(open(f"{w}/result-{p}.json")) for p in ("before", "after"))
fails = []
def gate(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)
for r in (b, a):
    p = r["phase"]
    gate(f"{p}: gateway objects created", r["create secret/model-def/endpoint"] == [200, 200, 200])
    gate(f"{p}: every outside probe refused 401", all(v == 401 for v in r["outside"].values()))
gate("before: judge job's gateway calls 401, upstream untouched", b["judge"]["upstream_calls"] == 0 and b["judge"]["job_gateway_status"] and set(b["judge"]["job_gateway_status"]) == {401})
gate("before: Detect Issues job's gateway calls 401, upstream untouched", b["detect_issues"]["upstream_calls"] == 0 and b["detect_issues"]["job_gateway_status"] and set(b["detect_issues"]["job_gateway_status"]) == {401})
gate("before: right token on gateway still 401 (unpatched plugin)", b["right token on gateway"] == 401)
gate("after: judge job succeeded, gateway 200, reached upstream", a["judge"]["job"] == "SUCCEEDED" and a["judge"]["upstream_calls"] > 0 and set(a["judge"]["job_gateway_status"]) == {200})
gate("after: Detect Issues job succeeded, gateway 200, reached upstream", a["detect_issues"]["job"] == "SUCCEEDED" and a["detect_issues"]["upstream_calls"] > 0 and set(a["detect_issues"]["job_gateway_status"]) == {200})
gate("after: right token on gateway 200", a["right token on gateway"] == 200)
up = open(f"{w}/upstream-after.jsonl").read()
gate("after: the internal token never reaches the upstream", token not in up and base64.b64encode(f"mlflow-internal:{token}".encode()).decode() not in up)
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
PY
