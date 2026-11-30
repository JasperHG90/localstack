#!/usr/bin/env bash
# Spike for mlflow-bifrost R2: can Terraform create MLflow AI Gateway objects
# (secret, model definition, endpoint) through MLflow's REST API behind
# mlflow-oidc-auth, idempotently, with no stored MLflow password?
#
# Local only: a dev Vault (hashicorp/vault:2.1.0) mints identity tokens, the
# vault 5.3.0 Terraform provider reads one through data "vault_generic_secret",
# and ghcr.io/jasperhg90/mlflow:v3.18.0-1 (oidc-auth, SQLite) takes it as a
# bearer on its `vault-workload` provider, as in services/mlflow.hcl.
# Exit 0 only when every check in client.py passes.
set -uo pipefail
IMAGE=ghcr.io/jasperhg90/mlflow:v3.18.0-1
VAULT_IMAGE=hashicorp/vault:2.1.0
TF_PLUGINS=/home/vscode/workspace/deployments/applications/.terraform/providers/registry.terraform.io/hashicorp/vault/5.3.0
WORK=$(mktemp -d)
NET=spike-mb2-$$
VAULT=spike-mb2-vault-$$
MLF=spike-mb2-mlflow-$$
cleanup() { docker exec -u 0 "$VAULT" rm -rf /w/tf >/dev/null 2>&1; docker rm -f "$VAULT" "$MLF" >/dev/null 2>&1; docker network rm "$NET" >/dev/null 2>&1; rm -rf "$WORK"; }
trap cleanup EXIT
docker network create "$NET" >/dev/null

# ---- Vault: dev server, two userpass entities, identity-token roles --------
docker run -d --name "$VAULT" --network "$NET" --platform linux/arm64 \
  -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 \
  -v "$WORK:/w" -v /usr/bin/terraform:/usr/local/bin/terraform:ro \
  -v "$TF_PLUGINS:/plugins/registry.terraform.io/hashicorp/vault/5.3.0:ro" \
  "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
ISS_HOST="http://$VAULT:8200"
vx write -f identity/oidc/config issuer="$ISS_HOST" >/dev/null 2>&1
vx write identity/oidc/key/mlflow allowed_client_ids=mlflow algorithm=RS256 >/dev/null
# Literal claims, like vault_identity_oidc_role.openviking_workload: the ACL
# on the role is the gate, not entity metadata.
vx write identity/oidc/role/mlflow-terraform key=mlflow client_id=mlflow ttl=600 \
  template='{"email":"terraform@mlflow.lab","groups":["developer"]}' >/dev/null
vx write identity/oidc/role/mlflow-alice key=mlflow client_id=mlflow ttl=600 \
  template='{"email":"alice@mlflow.lab","groups":["admin"]}' >/dev/null
vx write identity/oidc/role/mlflow-bob key=mlflow client_id=mlflow ttl=600 \
  template='{"email":"bob@mlflow.lab","groups":["developer"]}' >/dev/null
vx policy write mint - >/dev/null <<'HCL'
path "identity/oidc/token/*" { capabilities = ["read"] }
# The Terraform provider makes a child token first, as it does for the operator.
path "auth/token/create" { capabilities = ["update"] }
HCL
vx auth enable userpass >/dev/null
for u in op alice bob; do vx write auth/userpass/users/$u password=pw policies=mint >/dev/null; done
login() { vx login -method=userpass -token-only username="$1" password=pw; }
OP_TOKEN=$(login op); ALICE_TOKEN=$(login alice); BOB_TOKEN=$(login bob)
mint() { docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$1" "$VAULT" vault read -field=token "identity/oidc/token/$2"; }
ALICE_JWT=$(mint "$ALICE_TOKEN" mlflow-alice)
BOB_JWT=$(mint "$BOB_TOKEN" mlflow-bob)
ALICE_ENTITY=$(docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$ALICE_TOKEN" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/\1/p' | head -1)
echo "alice entity: $ALICE_ENTITY"

# ---- Terraform: mint the operator's token the way a root would -------------
mkdir -p "$WORK/tf"
cat > "$WORK/tf/main.tf" <<'TF'
terraform {
  required_providers {
    vault = { source = "hashicorp/vault", version = "5.3.0" }
  }
}
provider "vault" {}
data "vault_generic_secret" "mlflow_token" {
  path = "identity/oidc/token/mlflow-terraform"
}
output "token" {
  value     = data.vault_generic_secret.mlflow_token.data["token"]
  sensitive = true
}
TF
docker exec -u 0 -w /w/tf -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$OP_TOKEN" \
  -e TF_IN_AUTOMATION=1 "$VAULT" sh -c \
  'terraform init -plugin-dir=/plugins -input=false >/dev/null && terraform apply -no-color -auto-approve -input=false >/dev/null && terraform output -raw token' \
  > "$WORK/tf_token" 2> "$WORK/tf_err"
echo "terraform exit: $? (token bytes: $(wc -c < "$WORK/tf_token"))"; cat "$WORK/tf_err"
echo "token in state: $(grep -c '"token"' "$WORK/tf/terraform.tfstate" 2>/dev/null)"

# ---- MLflow: oidc-auth with the production provider pair -------------------
cat > "$WORK/providers.json" <<JSON
[
  {"id": "vault", "type": "oidc", "display_name": "Vault",
   "issuer": "$ISS_HOST/v1/identity/oidc/provider/lab",
   "discovery_url": "$ISS_HOST/v1/identity/oidc/provider/lab/.well-known/openid-configuration",
   "client_id": "browser-client", "audience": "browser-client"},
  {"id": "vault-workload", "type": "oidc", "interactive": false,
   "issuer": "$ISS_HOST/v1/identity/oidc",
   "discovery_url": "$ISS_HOST/v1/identity/oidc/.well-known/openid-configuration",
   "audience": "mlflow"}
]
JSON
vx write identity/oidc/provider/lab allowed_client_ids=browser-client >/dev/null 2>&1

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
"""REST calls a Terraform resource would make, as the Vault-minted bearer.

Checks marked GATE decide the exit code; INFO lines report without failing.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5000"
API = BASE + "/api/3.0/mlflow/gateway"
TF, ALICE, BOB = os.environ["TF_JWT"], os.environ["ALICE_JWT"], os.environ["BOB_JWT"]
failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  GATE {name}" + (f"  [{detail}]" if detail else ""))
    if not ok:
        failures.append(name)


def info(name, detail):
    print(f"INFO  {name}  [{detail}]")


def call(method, url, body=None, token=TF, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:300]}


def show(label, status, body):
    print(f"      {label}: HTTP {status} {json.dumps(body)[:400]}")


# --- 0. the Terraform-minted token is accepted and provisions a user ---------
check("0 terraform output a JWT", TF.count(".") == 2, f"{len(TF)} chars")
s, b = call("GET", BASE + "/api/2.0/mlflow/experiments/search", params={"max_results": 1})
show("search experiments as terraform", s, b)
check("0 bearer from vault-workload accepted, user provisioned on first use", s == 200)
s, b = call("GET", BASE + "/api/2.0/mlflow/experiments/search", params={"max_results": 1}, token=None)
check("0 no credential is refused", s in (401, 403), f"HTTP {s}")

# --- 1. create the three objects --------------------------------------------
SECRET = {"secret_name": "bifrost", "secret_value": {"api_key": "sk-bf-v1"}, "provider": "openai",
          "auth_config": {"api_base": "http://192.168.2.50:8080/v1"}}
s, b = call("POST", API + "/secrets/create", SECRET)
show("secrets/create", s, b)
check("1 secrets/create", s == 200 and "secret_id" in b.get("secret", {}))
secret_id = b.get("secret", {}).get("secret_id")
check("1 secret value not echoed", "sk-bf-v1" not in json.dumps(b))

MD = {"name": "bifrost-deepseek", "secret_id": secret_id, "provider": "openai",
      "model_name": "ollama/deepseek-v4.1-flash"}
s, b = call("POST", API + "/model-definitions/create", MD)
show("model-definitions/create", s, b)
check("1 model-definitions/create", s == 200)
md_id = b.get("model_definition", {}).get("model_definition_id")

EP = {"name": "bifrost", "model_configs": [{"model_definition_id": md_id, "linkage_type": "PRIMARY", "weight": 1}]}
s, b = call("POST", API + "/endpoints/create", EP)
show("endpoints/create", s, b)
check("1 endpoints/create", s == 200)
ep_id = b.get("endpoint", {}).get("endpoint_id")

# --- 2. duplicates: does create error, and with what? -----------------------
for label, path, body in (("secret", "/secrets/create", SECRET), ("model def", "/model-definitions/create", MD),
                          ("endpoint", "/endpoints/create", EP)):
    s, b = call("POST", API + path, body)
    show(f"duplicate {label}", s, b)
    check(f"2 duplicate {label} refused, not a second copy", s >= 400, f"HTTP {s} {b.get('error_code')}")

s, b = call("GET", API + "/secrets/list")
names = [x.get("secret_name") for x in b.get("secrets", [])]
check("2 one secret named bifrost after the duplicate", names.count("bifrost") == 1, str(names))
s, b = call("GET", API + "/model-definitions/list")
check("2 one model def after the duplicate",
      [x.get("name") for x in b.get("model_definitions", [])].count("bifrost-deepseek") == 1)

# --- 3. read back: get by name, get by id, list ------------------------------
s, b = call("GET", API + "/endpoints/get", params={"name": "bifrost"})
show("endpoints/get?name=bifrost", s, b)
check("3 endpoint get by name", s == 200 and b.get("endpoint", {}).get("endpoint_id") == ep_id)
s, b = call("GET", API + "/endpoints/get", params={"name": "nope"})
show("endpoints/get?name=nope", s, b)
info("get by name of a missing endpoint (plugin fails closed, so absent reads as denied)", f"HTTP {s}")
s, b = call("GET", API + "/endpoints/list")
check("3 list shows the creator its endpoint by name, so absence is readable",
      [e["name"] for e in b.get("endpoints", [])] == ["bifrost"], str([e["name"] for e in b.get("endpoints", [])]))
s, b = call("GET", API + "/secrets/get", params={"secret_id": secret_id})
show("secrets/get", s, b)
check("3 secret get by id, value masked", s == 200 and "sk-bf-v1" not in json.dumps(b))
s, b = call("GET", API + "/model-definitions/get", params={"model_definition_id": md_id})
check("3 model definition get by id", s == 200 and b["model_definition"]["model_name"] == "ollama/deepseek-v4.1-flash")
s, b = call("GET", API + "/secrets/get", params={"secret_id": "s-missing"})
info("secrets/get missing id", f"HTTP {s} {b.get('error_code')}")

# --- 4. update in place ------------------------------------------------------
s, b = call("POST", API + "/secrets/update", {"secret_id": secret_id, "secret_value": {"api_key": "sk-bf-v2"},
                                              "auth_config": {"api_base": "http://192.168.2.50:8080/v1"}})
show("secrets/update", s, b)
check("4 secrets/update (rotate key)", s == 200)
s, b = call("POST", API + "/model-definitions/update", {"model_definition_id": md_id, "model_name": "ollama/gemma4:31b"})
check("4 model-definitions/update", s == 200 and b.get("model_definition", {}).get("model_name") == "ollama/gemma4:31b",
      json.dumps(b)[:200])
s, b = call("POST", API + "/endpoints/update", {"endpoint_id": ep_id, "model_configs": EP["model_configs"]})
check("4 endpoints/update", s == 200, json.dumps(b)[:200])

# --- 4b. the default egress policy, without the two MLFLOW_GATEWAY_API_BASE_* vars
import subprocess  # noqa: E402

env = {k: v for k, v in os.environ.items() if not k.startswith("MLFLOW_GATEWAY_API_BASE")}
r = subprocess.run([sys.executable, "-I", "-c",
                    "from mlflow.utils.validation import _validate_gateway_secret_auth_config as v\n"
                    "try:\n v({'api_base': 'http://192.168.2.50:8080/v1'}); print('accepted')\n"
                    "except Exception as e: print('refused:', str(e)[:160])"], env=env, capture_output=True, text=True)
info("api_base http://192.168.2.50:8080/v1 under default env", r.stdout.strip() or r.stderr.strip()[-200:])

# --- 5. who sees it: admin alice yes, non-admin bob? --------------------------
s, b = call("GET", API + "/endpoints/list", token=ALICE)
show("endpoints/list as admin alice", s, {"names": [e["name"] for e in b.get("endpoints", [])]})
check("5 admin lists the endpoint (what the Detect Issues dialog reads)",
      "bifrost" in [e["name"] for e in b.get("endpoints", [])])
s, b = call("GET", API + "/endpoints/list", token=BOB)
info("endpoints/list as non-admin bob", f"HTTP {s} {[e['name'] for e in b.get('endpoints', [])]}")
s, b = call("GET", BASE + "/ajax-api/3.0/mlflow/gateway/endpoints/list", token=ALICE)
info("ajax-api endpoints/list as alice", f"HTTP {s} {[e['name'] for e in b.get('endpoints', [])]}")

# --- 6. delete and recreate (destroy, then apply again) ----------------------
# A second chain at the fake upstream, kept for the invocation checks below.
LS = {"secret_name": "local", "secret_value": {"api_key": "sk-local"}, "provider": "openai",
      "auth_config": {"api_base": "http://127.0.0.1:9999/v1"}}
s, b = call("POST", API + "/secrets/create", LS)
show("secrets/create local", s, b)
ls_id = b.get("secret", {}).get("secret_id")
s, b = call("POST", API + "/model-definitions/create",
            {"name": "local-md", "secret_id": ls_id, "provider": "openai", "model_name": "ollama/deepseek-v4.1-flash"})
lmd = b.get("model_definition", {}).get("model_definition_id")
s, b = call("POST", API + "/endpoints/create",
            {"name": "local", "model_configs": [{"model_definition_id": lmd, "linkage_type": "PRIMARY", "weight": 1}]})
show("endpoints/create local", s, b)

s1, b1 = call("DELETE", API + "/endpoints/delete", {"endpoint_id": ep_id})
s2, b2 = call("DELETE", API + "/model-definitions/delete", {"model_definition_id": md_id})
s3, b3 = call("DELETE", API + "/secrets/delete", {"secret_id": secret_id})
show("deletes endpoint/md/secret", (s1, s2, s3), [b1, b2, b3])
check("6 delete endpoint, model def, secret", (s1, s2, s3) == (200, 200, 200))
s, b = call("GET", API + "/endpoints/list")
check("6 endpoint gone from list after delete", "bifrost" not in [e["name"] for e in b.get("endpoints", [])])
s, b = call("GET", API + "/endpoints/get", params={"name": "bifrost"})
info("get by name after delete", f"HTTP {s}")
s, b = call("POST", API + "/secrets/create", SECRET)
sid2 = b.get("secret", {}).get("secret_id")
s, b = call("POST", API + "/model-definitions/create", {**MD, "secret_id": sid2})
mid2 = b.get("model_definition", {}).get("model_definition_id")
s, b = call("POST", API + "/endpoints/create", {"name": "bifrost", "model_configs": [{"model_definition_id": mid2, "linkage_type": "PRIMARY", "weight": 1}]})
check("6 same names recreate after delete", s == 200, f"HTTP {s} {json.dumps(b)[:200]}")

# --- 7. does the endpoint serve? -----------------------------------------------
chat = {"model": "local", "messages": [{"role": "user", "content": "hi"}]}
s, b = call("POST", BASE + "/gateway/mlflow/v1/chat/completions", chat, token=ALICE)
show("gateway/mlflow/v1/chat/completions model=local as alice", s, b)
check("7 bearer call through endpoint `local` reaches the upstream", s == 200)

s, b = call("POST", BASE + "/gateway/mlflow/v1/chat/completions", chat, token=None)
info("same call with no credential (what a job worker sends)", f"HTTP {s} {json.dumps(b)[:200]}")

# --- 8. Detect Issues on the endpoint, as a server job --------------------------
os.environ["MLFLOW_TRACKING_URI"] = BASE
os.environ["MLFLOW_TRACKING_TOKEN"] = ALICE
import mlflow  # noqa: E402

exp = mlflow.set_experiment("spike")
with mlflow.start_span(name="agent") as sp:
    sp.set_inputs({"q": "2+2"})
    sp.set_outputs({"a": "5"})
time.sleep(3)
before = open("/w/upstream.jsonl").read().count("\n") if os.path.exists("/w/upstream.jsonl") else 0
req = {"experiment_id": exp.experiment_id, "trace_ids": [sp.trace_id], "categories": ["correctness"],
       "provider": "openai", "endpoint_name": "local"}
s, b = call("POST", BASE + "/ajax-api/3.0/mlflow/issues/invoke", req, token=ALICE)
show("issues/invoke endpoint_name=local as alice", s, b)
for _ in range(60):
    after = open("/w/upstream.jsonl").read().count("\n") if os.path.exists("/w/upstream.jsonl") else 0
    if after > before:
        break
    time.sleep(1)
time.sleep(2)
run_id = b.get("run_id")
status = None
if run_id:
    rs, rb = call("GET", BASE + "/api/2.0/mlflow/runs/get", params={"run_id": run_id}, token=ALICE)
    status = rb.get("run", {}).get("info", {}).get("status")
info("Detect Issues via gateway endpoint (job worker)", f"upstream calls {after - before}, run status {status}")

print()
print("RESULT:", "all GATE checks passed" if not failures else f"{len(failures)} failed: {failures}")
sys.exit(1 if failures else 0)
PY

docker run -d --name "$MLF" --network "$NET" --platform linux/arm64 -v "$WORK:/w" -w /tmp \
  -e MLFLOW_BACKEND_STORE_URI=sqlite:////w/mlflow.db \
  -e OIDC_USERS_DB_URI=sqlite:////w/auth.db \
  -e AUTH_PROVIDERS_FILE=/w/providers.json \
  -e OIDC_SCOPE="openid email groups" -e OIDC_USERNAME_FIELD=email -e OIDC_DISPLAY_NAME_FIELD=email \
  -e OIDC_GROUP_NAME="developer,admin" -e OIDC_ADMIN_GROUP_NAME="developer,admin" \
  -e OIDC_CLIENT_SECRET_VAULT=x -e SECRET_KEY=spike-secret \
  -e OIDC_PROVISION_ON_BEARER_AUTH=true \
  -e MLFLOW_CRYPTO_KEK_PASSPHRASE=spike-kek-passphrase \
  -e MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES=http,https \
  -e MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS=true \
  --entrypoint bash "$IMAGE" -c \
  'python -I /w/fake.py 9999 /w/upstream.jsonl & exec mlflow server --app-name oidc-auth --backend-store-uri sqlite:////w/mlflow.db --host 127.0.0.1 --port 5000 --workers 1 > /w/server.log 2>&1' >/dev/null
for i in $(seq 120); do
  docker exec "$MLF" python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5000/health')" >/dev/null 2>&1 && break; sleep 1
done
echo "mlflow up after ${i}s"

# alice is the operator signing in as an admin; bearer provisioning never
# makes an admin (OIDC_TRUST_BEARER_GROUP_CLAIMS off), so she is seeded the
# way a browser sign-in would leave her: admin, bound to her subject.
docker exec -e OIDC_USERS_DB_URI=sqlite:////w/auth.db -e AUTH_PROVIDERS_FILE=/w/providers.json "$MLF" \
  python -I -c "
from mlflow_oidc_auth.store import store
store.create_user('alice@mlflow.lab', 'alice', is_admin=True)
store.user_identity_repo.link('vault-workload', '$ALICE_ENTITY', 'alice@mlflow.lab')
print('seeded admin alice')" 2>&1 | tail -1

docker exec -e TF_JWT="$(cat "$WORK/tf_token")" -e ALICE_JWT="$ALICE_JWT" -e BOB_JWT="$BOB_JWT" \
  "$MLF" python -I /w/client.py
rc=$?
echo "== upstream requests"; cat "$WORK/upstream.jsonl" 2>/dev/null
echo "== server log: provisioning"
grep -a -E 'Provision' "$WORK/server.log"
echo "== server log: chat calls through the gateway and the job's judge errors"
grep -a -E 'issues/invoke|/gateway/mlflow/v1/chat/completions|ChatCompletionError|Authentication required' "$WORK/server.log" | tail -20
exit $rc
