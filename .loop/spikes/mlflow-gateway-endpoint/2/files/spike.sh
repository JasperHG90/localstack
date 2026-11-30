#!/usr/bin/env bash
# Spike for mlflow-gateway-endpoint R2: can the Terraform-provisioned, non-admin
# user (terraform@mlflow.lab, made by OIDC_PROVISION_ON_BEARER_AUTH from a
# vault-workload bearer) both create the `bifrost` gateway endpoint over REST
# and be the identity MLflow's job workers (UI judge, Detect Issues) name on
# their gateway calls, with spike 1's plugin patch applied?
#
# One server, started once with the job env already naming terraform@mlflow.lab
# (it does not exist yet). Order:
#   pre-apply: alice (admin) makes endpoint `pre`, runs a judge and Detect
#              Issues on it while terraform@mlflow.lab does not exist.
#   apply:     terraform bearer provisions the user and creates
#              secret/model-definition/endpoint `bifrost` at a fake upstream.
#   jobs:      alice runs a UI judge and Detect Issues on `bifrost`.
#   control:   alice runs a judge on `pre` again: the internal user has no
#              grant there, which shows whether endpoint USE matters.
#   lists:     alice's and a non-admin developer's endpoint lists.
#   outside:   spike 1's seven probes, renamed to terraform@mlflow.lab.
# Exit 0 only when every GATE holds.
set -uo pipefail
HERE=/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw2
PATCH=$HERE/oidc-internal-gateway-token.patch
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-1
VAULT_IMAGE=hashicorp/vault:2.1.0
PLUGIN_FILE=/usr/local/lib/python3.11/site-packages/mlflow_oidc_auth/middleware/auth_middleware.py
WORK=$(mktemp -d)
NET=spike-gw2-$$
VAULT=spike-gw2-vault-$$
MLF=spike-gw2-mlf-$$
PATCHED=spike-gw2-patched:$$
cleanup() {
  docker rm -f "$VAULT" "$MLF" >/dev/null 2>&1
  docker network rm "$NET" >/dev/null 2>&1
  docker rmi "$PATCHED" >/dev/null 2>&1
  rm -rf "$WORK"
}
trap cleanup EXIT
chmod 777 "$WORK"
docker network create "$NET" >/dev/null

# ---- patched image (spike 1's patch, unchanged) ------------------------------
mkdir -p "$WORK/build/a/mlflow_oidc_auth/middleware"
docker run --rm --entrypoint cat "$IMAGE" "$PLUGIN_FILE" > "$WORK/build/a/mlflow_oidc_auth/middleware/auth_middleware.py"
( cd "$WORK/build/a" && patch -p1 --no-backup-if-mismatch < "$PATCH" ) || { echo "patch did not apply"; exit 2; }
cp "$WORK/build/a/mlflow_oidc_auth/middleware/auth_middleware.py" "$WORK/build/auth_middleware.py"
printf 'FROM %s\nCOPY auth_middleware.py %s\nRUN python -I -c "import mlflow_oidc_auth.middleware.auth_middleware as m; assert m._internal_gateway_user"\n' \
  "$IMAGE" "$PLUGIN_FILE" > "$WORK/build/Dockerfile"
docker build -q -t "$PATCHED" "$WORK/build" >/dev/null || { echo "patched image build failed"; exit 2; }
echo "patched image built"

# ---- local issuer: terraform (literal claims), alice (admin), bob (developer)
docker run -d --name "$VAULT" --network "$NET" --platform linux/arm64 \
  -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 \
  "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
ISS="http://$VAULT:8200"
vx write -f identity/oidc/config issuer="$ISS" >/dev/null 2>&1
vx write identity/oidc/key/mlflow allowed_client_ids=mlflow algorithm=RS256 >/dev/null
vx write identity/oidc/role/mlflow-terraform key=mlflow client_id=mlflow ttl=1800 \
  template='{"email":"terraform@mlflow.lab","groups":["developer"]}' >/dev/null
vx write identity/oidc/role/mlflow-alice key=mlflow client_id=mlflow ttl=1800 \
  template='{"email":"alice@mlflow.lab","groups":["admin"]}' >/dev/null
vx write identity/oidc/role/mlflow-bob key=mlflow client_id=mlflow ttl=1800 \
  template='{"email":"bob@mlflow.lab","groups":["developer"]}' >/dev/null
printf 'path "identity/oidc/token/*" { capabilities = ["read"] }\n' | vx policy write mint - >/dev/null
vx auth enable userpass >/dev/null
for u in op alice bob; do vx write auth/userpass/users/$u password=pw policies=mint >/dev/null; done
login() { vx login -method=userpass -token-only username="$1" password=pw; }
mint() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault read -field=token "identity/oidc/token/$2"; }
OP_TOKEN=$(login op); ALICE_TOKEN=$(login alice); BOB_TOKEN=$(login bob)
TF_JWT=$(mint "$OP_TOKEN" mlflow-terraform)
ALICE_JWT=$(mint "$ALICE_TOKEN" mlflow-alice)
BOB_JWT=$(mint "$BOB_TOKEN" mlflow-bob)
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
            f.write(json.dumps({"path": self.path, "auth": self.headers.get("Authorization"), "model": model}) + "\n")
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

cat > "$WORK/client.py" <<'PY'
import base64, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

BASE = "http://127.0.0.1:5050"
TF, ALICE, BOB = os.environ["TF_JWT"], os.environ["ALICE_JWT"], os.environ["BOB_JWT"]
TOKEN = os.environ["_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN"]
IU = "terraform@mlflow.lab"
UP, LOG = "/w/upstream.jsonl", "/w/server.log"
fails = []


def gate(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + "GATE " + name + (f"  [{detail}]" if detail != "" else ""))
    if not ok:
        fails.append(name)


def info(name, detail):
    print(f"INFO {name}  [{detail}]")


def call(method, path, body=None, headers=None, host="mlflow.lab"):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Host", host)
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
    b = {}
    for _ in range(limit):
        s, b = call("GET", f"/ajax-api/3.0/mlflow/jobs/{job_id}", headers=bearer(ALICE))
        if b.get("status") in ("SUCCEEDED", "FAILED", "TIMEOUT", "CANCELED"):
            return b["status"], b
        time.sleep(1)
    return "WAITING", b


def make_chain(name, token, model):
    s1, b = call("POST", "/api/3.0/mlflow/gateway/secrets/create",
                 {"secret_name": name, "secret_value": {"api_key": f"sk-{name}"}, "provider": "openai",
                  "auth_config": {"api_base": "http://127.0.0.1:9999/v1"}}, bearer(token))
    sid = b.get("secret", {}).get("secret_id")
    s2, b = call("POST", "/api/3.0/mlflow/gateway/model-definitions/create",
                 {"name": f"{name}-md", "secret_id": sid, "provider": "openai", "model_name": model}, bearer(token))
    mid = b.get("model_definition", {}).get("model_definition_id")
    s3, b = call("POST", "/api/3.0/mlflow/gateway/endpoints/create",
                 {"name": name, "model_configs": [{"model_definition_id": mid, "linkage_type": "PRIMARY", "weight": 1}]},
                 bearer(token))
    return [s1, s2, s3]


def user_row(name):
    from mlflow_oidc_auth.store import store
    try:
        u = store.get_user(name)
        return {"exists": True, "is_admin": bool(u.is_admin)}
    except Exception as e:
        return {"exists": False, "err": type(e).__name__}


def perm(endpoint, user):
    from mlflow_oidc_auth.utils.permissions import effective_gateway_endpoint_permission
    try:
        p = effective_gateway_endpoint_permission(endpoint, user)
        return {"permission": p.permission.name, "can_use": p.permission.can_use, "kind": getattr(p, "kind", None)}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:200]}


os.environ["MLFLOW_TRACKING_URI"] = BASE
os.environ["MLFLOW_TRACKING_TOKEN"] = ALICE
saved_user, saved_pw = os.environ.pop("MLFLOW_TRACKING_USERNAME"), os.environ.pop("MLFLOW_TRACKING_PASSWORD")
import mlflow  # noqa: E402
from mlflow.genai.judges import make_judge  # noqa: E402

exp = mlflow.set_experiment("spike")
with mlflow.start_span(name="agent") as sp:
    sp.set_inputs({"q": "2+2"})
    sp.set_outputs({"a": "5"})
time.sleep(3)
tid = sp.trace_id


def run_judge(endpoint):
    judge = make_judge(name=f"judge_{endpoint}", instructions="Is {{ outputs }} a correct answer to {{ inputs }}?",
                       model=f"gateway:/{endpoint}", feedback_value_type=bool)
    up0, log0 = upstream_count(), log_size()
    s, b = call("POST", "/ajax-api/3.0/mlflow/scorer/invoke",
                {"experiment_id": exp.experiment_id, "serialized_scorer": json.dumps(judge.model_dump()),
                 "trace_ids": [tid], "log_assessments": True}, bearer(ALICE))
    jobs = b.get("jobs", [])
    jst, jb = wait_job(jobs[0]["job_id"]) if jobs else ("NO JOB", b)
    time.sleep(1)
    result = json.dumps(jb.get("result"))
    return {"invoke": s, "job": jst, "upstream_calls": upstream_count() - up0,
            "gateway_status": gateway_statuses(log0), "scorer_error": "SCORER_ERROR" in result,
            "result": result[:240]}


def run_detect(endpoint):
    up0, log0 = upstream_count(), log_size()
    s, b = call("POST", "/ajax-api/3.0/mlflow/issues/invoke",
                {"experiment_id": exp.experiment_id, "trace_ids": [tid], "categories": ["correctness"],
                 "provider": "openai", "endpoint_name": endpoint}, bearer(ALICE))
    dst, db = wait_job(b["job_id"]) if "job_id" in b else ("NO JOB", b)
    run_status = None
    if b.get("run_id"):
        _, rb = call("GET", f"/api/2.0/mlflow/runs/get?run_id={b['run_id']}", headers=bearer(ALICE))
        run_status = rb.get("run", {}).get("info", {}).get("status")
    time.sleep(1)
    return {"invoke": s, "job": dst, "run": run_status, "upstream_calls": upstream_count() - up0,
            "gateway_status": gateway_statuses(log0),
            "error": json.dumps(db.get("result"))[:240] if dst != "SUCCEEDED" else None}


chat = lambda m: {"model": m, "messages": [{"role": "user", "content": "hi"}]}  # noqa: E731
G = "/gateway/mlflow/v1/chat/completions"

# --- pre-apply: the job env names terraform@mlflow.lab, which does not exist --------
print("== pre-apply (terraform@mlflow.lab not provisioned)")
info("internal user row before apply", user_row(IU))
gate("pre: alice creates endpoint `pre`", make_chain("pre", ALICE, "pre-model") == [200, 200, 200])
info("pre: right token naming the missing user, direct", call("POST", G, chat("pre"), {"Authorization": basic(IU, TOKEN)})[0])
r = run_judge("pre")
info("pre: judge on `pre`", r)
gate("pre: judge gateway call refused, upstream untouched", r["upstream_calls"] == 0 and r["gateway_status"] and set(r["gateway_status"]) <= {401, 403})
r = run_detect("pre")
info("pre: Detect Issues on `pre`", r)
gate("pre: Detect Issues refused, upstream untouched", r["upstream_calls"] == 0 and r["job"] != "SUCCEEDED")

# --- apply: Terraform's bearer provisions the user and creates `bifrost` ------------
print("== apply (terraform bearer)")
gate("apply: terraform bearer creates secret/model-def/endpoint bifrost",
     make_chain("bifrost", TF, "ollama/deepseek-v4.1-flash") == [200, 200, 200])
row = user_row(IU)
gate("apply: terraform@mlflow.lab provisioned, non-admin", row.get("exists") and row.get("is_admin") is False, row)
p = perm("bifrost", IU)
gate("apply: internal user's effective permission on bifrost can_use", p.get("can_use") is True, p)
info("internal user's effective permission on `pre` (alice's)", perm("pre", IU))

# --- jobs on `bifrost` as admin alice -------------------------------------------
print("== jobs on bifrost")
r = run_judge("bifrost")
info("judge on bifrost", r)
gate("judge: job SUCCEEDED, gateway 200, upstream reached, no SCORER_ERROR",
     r["job"] == "SUCCEEDED" and r["upstream_calls"] > 0 and set(r["gateway_status"]) == {200} and not r["scorer_error"])
r = run_detect("bifrost")
info("Detect Issues on bifrost", r)
gate("detect: job SUCCEEDED, run FINISHED, gateway 200, upstream reached",
     r["job"] == "SUCCEEDED" and r["run"] == "FINISHED" and r["upstream_calls"] > 0 and set(r["gateway_status"]) == {200})
models = [json.loads(l)["model"] for l in open(UP)]
info("models the upstream saw", sorted(set(models)))

# --- control: does endpoint USE matter for the internal user? ------------------------
print("== control: judge on `pre` (alice's endpoint, internal user has no grant)")
r = run_judge("pre")
info("judge on `pre` after apply", r)
info("USE matters for the internal user", "yes, refused" if r["upstream_calls"] == 0 else "no, it got through")

# --- lists ---------------------------------------------------------------------
print("== endpoint lists")
for who, tok in (("alice (admin)", ALICE), ("bob (developer)", BOB)):
    for api in ("/ajax-api/3.0/mlflow/gateway/endpoints/list", "/api/3.0/mlflow/gateway/endpoints/list"):
        s, b = call("GET", api, headers=bearer(tok))
        names = sorted(e["name"] for e in b.get("endpoints", []))
        info(f"{who} {api}", f"HTTP {s} {names}")
        if who.startswith("alice") and "ajax" in api:
            gate("alice's ajax endpoints/list (UI dropdown) shows bifrost", "bifrost" in names, names)
info("bob effective permission on bifrost", perm("bifrost", "bob@mlflow.lab"))
info("bob direct gateway call model=bifrost", call("POST", G, chat("bifrost"), bearer(BOB))[0])

# --- outside probes (spike 1's seven) -------------------------------------------
probes = {
    "no credential": call("POST", G, chat("bifrost"))[0],
    "forged X-Forwarded-For/X-Real-IP 127.0.0.1": call("POST", G, chat("bifrost"), {"X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1", "Forwarded": "for=127.0.0.1"})[0],
    "Basic iu:wrong": call("POST", G, chat("bifrost"), {"Authorization": basic(IU, "wrong")})[0],
    "X-MLflow-Authorization iu:wrong": call("POST", G, chat("bifrost"), {"X-MLflow-Authorization": basic(IU, "wrong")})[0],
    "Basic iu:token[:-1]": call("POST", G, chat("bifrost"), {"Authorization": basic(IU, TOKEN[:-1])})[0],
    "right token on a non-gateway path": call("GET", "/api/2.0/mlflow/experiments/search?max_results=1", headers={"Authorization": basic(IU, TOKEN)})[0],
    "right token, unknown user": call("POST", G, chat("bifrost"), {"Authorization": basic("nobody", TOKEN)})[0],
}
info("outside probes", probes)
gate("all seven outside probes 401", all(v == 401 for v in probes.values()))
s = call("POST", G, chat("bifrost"), {"Authorization": basic(IU, TOKEN)})[0]
gate("right token as terraform@mlflow.lab on gateway 200", s == 200, s)
up = open(UP).read()
gate("internal token never reaches the upstream", TOKEN not in up and base64.b64encode(f"{IU}:{TOKEN}".encode()).decode() not in up)
print("RESULT:", "all gates passed" if not fails else f"{len(fails)} failed: {fails}")
sys.exit(1 if fails else 0)
PY

TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
# Env set from the start, naming a user that does not exist yet, as the job
# will be on the first deploy before Terraform's endpoint apply.
docker run -d --name "$MLF" --network "$NET" --platform linux/arm64 -v "$WORK:/w" -w /tmp \
  -e MLFLOW_BACKEND_STORE_URI=sqlite:////w/mlflow.db \
  -e OIDC_USERS_DB_URI=sqlite:////w/auth.db \
  -e AUTH_PROVIDERS_FILE=/w/providers.json \
  -e OIDC_SCOPE="openid email groups" -e OIDC_USERNAME_FIELD=email -e OIDC_DISPLAY_NAME_FIELD=email \
  -e OIDC_GROUP_NAME="developer,admin" -e OIDC_ADMIN_GROUP_NAME="developer,admin" \
  -e OIDC_CLIENT_SECRET_VAULT=x -e SECRET_KEY=spike-secret -e TRUSTED_PROXIES=127.0.0.1 \
  -e OIDC_PROVISION_ON_BEARER_AUTH=true \
  -e MLFLOW_CRYPTO_KEK_PASSPHRASE=spike-kek-passphrase \
  -e MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES=http,https \
  -e MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS=true \
  -e MLFLOW_GATEWAY_URI=http://127.0.0.1:5050 \
  -e _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN="$TOKEN" \
  -e MLFLOW_TRACKING_USERNAME=terraform@mlflow.lab -e MLFLOW_TRACKING_PASSWORD="$TOKEN" \
  --entrypoint bash "$PATCHED" -c \
  "python -I /w/fake.py 9999 /w/upstream.jsonl & exec mlflow server --app-name oidc-auth --backend-store-uri sqlite:////w/mlflow.db --host 0.0.0.0 --port 5050 --workers 1 --allowed-hosts mlflow.lab,127.0.0.1:5050 --cors-allowed-origins https://mlflow.lab > /w/server.log 2>&1" >/dev/null
for i in $(seq 120); do
  docker exec "$MLF" python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5050/health')" >/dev/null 2>&1 && break; sleep 1
done
echo "mlflow up after ${i}s"
# Only alice is seeded: the operator after a browser sign-in. terraform and bob
# are made by bearer provisioning.
docker exec -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" \
  python -I -c "
from mlflow_oidc_auth.store import store
store.create_user('alice@mlflow.lab', 'alice', is_admin=True)
store.user_identity_repo.link('vault-workload', '$ALICE_ENTITY', 'alice@mlflow.lab')
print('seeded admin alice')" 2>&1 | grep seeded

docker exec -e TF_JWT="$TF_JWT" -e ALICE_JWT="$ALICE_JWT" -e BOB_JWT="$BOB_JWT" \
  -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" python -I /w/client.py
rc=$?
echo "== upstream requests"; cat "$WORK/upstream.jsonl" 2>/dev/null
echo "== server log: provisioning, gateway calls, auth failures"
grep -a -E 'Provision|gateway/mlflow/v1/chat/completions|Authentication failed|Permission denied|ChatCompletionError' "$WORK/server.log" | tail -40
exit $rc
