#!/usr/bin/env bash
# Spike 3 for mlflow-kmctl-traces: does a jwt auth role with
# bound_claims_type = "glob" admit kmctl's knowledge-audit job on all three
# refs its triggers give (refs/pull/N/merge, refs/heads/main, a branch), and
# still refuse another repository, another workflow file, another Environment,
# and lookalikes? The existing string-typed role shape (machine_roles.tf
# github_ci) is the control.
#
# A local Vault dev server, jwt auth trusting a local RSA key, and GitHub-shaped
# tokens signed with it. The role binds repository, environment and
# workflow_ref, with ref left free. Exit 0 only when every GATE holds.
set -uo pipefail
VAULT_IMAGE=hashicorp/vault:2.1.0
WORK=$(mktemp -d)
VAULT=spike-kt3-vault-$$
cleanup() {
  docker rm -f "$VAULT" >/dev/null 2>&1
  docker run --rm -v "$WORK:/w" python:3.12-slim rm -rf /w/venv >/dev/null 2>&1
  rm -rf "$WORK"
}
trap cleanup EXIT
chmod 777 "$WORK"

docker run --rm -v "$WORK:/w" python:3.12-slim bash -c "python -m venv /w/venv && /w/venv/bin/pip -q install pyjwt cryptography 2>&1 | grep -v notice | tail -1" || exit 2
cat > "$WORK/tok.py" <<'PY'
import json, sys, time, jwt
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
key_file = Path("/w/key.pem")
if sys.argv[1] == "init":
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_file.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    Path("/w/pub.pem").write_bytes(k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    sys.exit()
repo, ref, env, wf = sys.argv[1:5]
now = int(time.time())
claims = {"iss": "https://token.actions.githubusercontent.com", "aud": "vault.io", "iat": now, "nbf": now, "exp": now + 300,
          "sub": f"repo:{repo}:environment:{env}", "repository": repo, "ref": ref, "environment": env,
          "workflow_ref": f"{repo}/.github/workflows/{wf}@{ref}"}
print(jwt.encode(claims, key_file.read_text(), algorithm="RS256"))
PY
PY_RUN="docker run --rm -v $WORK:/w python:3.12-slim /w/venv/bin/python -I /w/tok.py"
$PY_RUN init

docker run -d --name "$VAULT" -v "$WORK:/w" -e VAULT_DEV_ROOT_TOKEN_ID=root -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200 "$VAULT_IMAGE" server -dev >/dev/null
vx() { docker exec -i -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN=root "$VAULT" vault "$@"; }
for i in $(seq 30); do vx status >/dev/null 2>&1 && break; sleep 1; done
vx auth enable -path=jwt-github jwt >/dev/null
vx write auth/jwt-github/config jwt_validation_pubkeys=@/w/pub.pem bound_issuer=https://token.actions.githubusercontent.com >/dev/null

R=JasperHG90/kmctl
WF=knowledge-audit.yml
vx write auth/jwt-github/role/kmctl-knowledge-audit - >/dev/null <<JSON
{"role_type": "jwt", "bound_audiences": ["vault.io"], "user_claim": "repository",
 "bound_claims_type": "glob",
 "bound_claims": {"repository": "$R", "environment": "lab", "workflow_ref": "$R/.github/workflows/$WF@refs/*"},
 "token_policies": ["default"], "token_ttl": 300, "token_max_ttl": 600}
JSON
# Control: the shape every caller has today, string-typed and bound on ref.
vx write auth/jwt-github/role/control - >/dev/null <<JSON
{"role_type": "jwt", "bound_audiences": ["vault.io"], "user_claim": "repository",
 "bound_claims_type": "string",
 "bound_claims": {"repository": "$R", "ref": "refs/heads/main", "environment": "lab", "workflow_ref": "$R/.github/workflows/$WF@refs/heads/main"},
 "token_policies": ["default"], "token_ttl": 300, "token_max_ttl": 600}
JSON

fails=0
try() {  # expect role repo ref env workflow
  local want=$1 role=$2; shift 2
  local tok; tok=$($PY_RUN "$@")
  if vx write -field=token auth/jwt-github/login role="$role" jwt="$tok" >/dev/null 2>&1; then got=allow; else got=deny; fi
  if [ "$got" = "$want" ]; then echo "PASS GATE $role: $want  [$*]"; else echo "FAIL GATE $role: want $want got $got  [$*]"; fails=$((fails+1)); fi
}
echo "== the three refs kmctl's triggers give"
try allow kmctl-knowledge-audit $R refs/pull/42/merge lab $WF
try allow kmctl-knowledge-audit $R refs/heads/main lab $WF
try allow kmctl-knowledge-audit $R refs/heads/feat/new-audit lab $WF
echo "== must be refused"
try deny kmctl-knowledge-audit JasperHG90/kmctl-fork refs/heads/main lab $WF
try deny kmctl-knowledge-audit JasperHG90/kmctlx refs/heads/main lab $WF
try deny kmctl-knowledge-audit someone/kmctl refs/heads/main lab $WF
try deny kmctl-knowledge-audit $R refs/heads/main lab other.yml
try deny kmctl-knowledge-audit $R refs/heads/main lab knowledge-audit.yaml
try deny kmctl-knowledge-audit $R refs/heads/main lab sub/knowledge-audit.yml
try deny kmctl-knowledge-audit $R refs/heads/main production $WF
try deny kmctl-knowledge-audit $R refs/heads/main lab-other $WF
echo "== workflow_ref lookalikes: a token whose workflow_ref is crafted, other claims honest"
tok_wr() {  # want workflow_ref
  local want=$1 wr=$2 tok
  tok=$(docker run --rm -v "$WORK:/w" python:3.12-slim /w/venv/bin/python -I -c "
import time, jwt; now=int(time.time())
print(jwt.encode({'iss':'https://token.actions.githubusercontent.com','aud':'vault.io','iat':now,'nbf':now,'exp':now+300,'sub':'x','repository':'$R','ref':'refs/heads/main','environment':'lab','workflow_ref':'$wr'}, open('/w/key.pem').read(), algorithm='RS256'))")
  if vx write -field=token auth/jwt-github/login role=kmctl-knowledge-audit jwt="$tok" >/dev/null 2>&1; then got=allow; else got=deny; fi
  if [ "$got" = "$want" ]; then echo "PASS GATE workflow_ref $want  [$wr]"; else echo "FAIL GATE workflow_ref want $want got $got  [$wr]"; fails=$((fails+1)); fi
}
tok_wr deny "evil/repo/.github/workflows/x.yml@refs/heads/main/$R/.github/workflows/$WF@refs/heads/main"
tok_wr deny "$R/.github/workflows/$WF"
tok_wr deny "$R/.github/workflows/$WF@main"
echo "== control (today's string role) refuses the non-main refs"
try deny control $R refs/pull/42/merge lab $WF
try deny control $R refs/heads/feat/new-audit lab $WF
try allow control $R refs/heads/main lab $WF
echo "== the entity a glob login maps to (alias = repository, the same on every ref)"
for ref in refs/pull/1/merge refs/heads/main; do
  t=$($PY_RUN $R $ref lab $WF)
  vt=$(vx write -field=token auth/jwt-github/login role=kmctl-knowledge-audit jwt="$t")
  docker exec -e VAULT_ADDR=http://127.0.0.1:8200 -e VAULT_TOKEN="$vt" "$VAULT" vault token lookup -format=json | sed -n 's/.*"entity_id": "\([^"]*\)".*/INFO entity on '"${ref//\//\\/}"': \1/p' | head -1
done
echo "RESULT: $([ $fails = 0 ] && echo 'all gates passed' || echo "$fails failed")"
[ $fails = 0 ]
