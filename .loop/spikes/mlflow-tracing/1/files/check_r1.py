"""Spike R1 (mlflow-tracing): does mlflow-oidc-auth 11.5.0 accept Vault's two issuers?

Run with:
  uv run --no-project -q --with mlflow-oidc-auth==11.5.0 python -I check_r1.py

Exits 0 only when every check passes, i.e. the risk does not hold.
Reads public Vault discovery and JWKS only; never authenticates.
"""

import base64
import inspect
import json
import os
import sys
import tempfile
import time
import urllib.request

HOST = "vault.lab.orangecluster.nl"
LAB_ISS = f"https://{HOST}/v1/identity/oidc/provider/lab"
ID_ISS = f"https://{HOST}/v1/identity/oidc"
LAB_CLIENT = "mlflow-client-id-placeholder"
WORKLOAD_AUD = "mlflow"

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    if not ok:
        failures.append(name)


def get_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


# --- A. What Vault really advertises ---------------------------------------
lab = get_json(f"{LAB_ISS}/.well-known/openid-configuration")
ident = get_json(f"{ID_ISS}/.well-known/openid-configuration")
print("lab discovery:", json.dumps({k: lab.get(k) for k in ("issuer", "scopes_supported", "response_types_supported", "grant_types_supported", "code_challenge_methods_supported", "userinfo_endpoint")}))
print("identity discovery:", json.dumps(ident))
check("A1 lab issuer is the provider path", lab["issuer"] == LAB_ISS, lab["issuer"])
check("A2 lab supports openid+email+groups scopes", {"openid", "email", "groups"} <= set(lab["scopes_supported"]))
check("A3 lab does code flow with S256 PKCE", "code" in lab["response_types_supported"] and "S256" in lab["code_challenge_methods_supported"])
check("A4 lab signs RS256", "RS256" in lab["id_token_signing_alg_values_supported"])
print("NOTE  lab advertises profile:", "profile" in lab["scopes_supported"], " offline_access:", "offline_access" in lab["scopes_supported"])
check("A5 identity issuer is the bare /v1/identity/oidc", ident["issuer"] == ID_ISS, ident["issuer"])

# --- B. Two providers in one registry ---------------------------------------
tmp = tempfile.mkdtemp()
os.environ.update(
    {
        "OIDC_USERS_DB_URI": f"sqlite:///{tmp}/auth.db",
        "OIDC_SCOPE": "openid email groups",
        "OIDC_USERNAME_FIELD": "email",
        "OIDC_DISPLAY_NAME_FIELD": "email",
        "OIDC_GROUP_NAME": "developer,admin",
        "OIDC_ADMIN_GROUP_NAME": "admin",
        "OIDC_CLIENT_SECRET_VAULT": "x",
        "AUTH_PROVIDERS": json.dumps(
            [
                {"id": "vault", "type": "oidc", "issuer": LAB_ISS, "discovery_url": f"{LAB_ISS}/.well-known/openid-configuration", "client_id": LAB_CLIENT, "audience": LAB_CLIENT, "admin_source": "claims"},
                {"id": "vault-workload", "type": "oidc", "interactive": False, "issuer": ID_ISS, "discovery_url": f"{ID_ISS}/.well-known/openid-configuration", "audience": WORKLOAD_AUD},
            ]
        ),
    }
)

from mlflow_oidc_auth.config import config  # noqa: E402
from mlflow_oidc_auth import auth  # noqa: E402

reg = config.AUTH_PROVIDERS
check("B1 registry keeps both providers, no errors", [p.id for p in reg.providers] == ["vault", "vault-workload"] and not reg.errors, f"{[p.id for p in reg.providers]} errors={reg.errors}")
check("B2 only the lab provider is offered for browser login", [p.id for p in reg.interactive_providers()] == ["vault"])

# --- C. The plugin's own JWKS fetch works against both real Vault issuers ---
for p in reg.providers:
    jwks = auth._get_provider_jwks(p)
    check(f"C plugin fetches JWKS for {p.id} via discovery", len(jwks.get("keys", [])) > 0, f"{len(jwks.get('keys', []))} keys")

# --- D. Bearer tokens: issuer picks the provider, keys/aud are per provider ---
from joserfc import jwt as jjwt  # noqa: E402
from joserfc.jwk import RSAKey  # noqa: E402

keys = {"vault": RSAKey.generate_key(2048, parameters={"kid": "lab"}), "vault-workload": RSAKey.generate_key(2048, parameters={"kid": "idt"})}
auth._get_provider_jwks = lambda provider, force_refresh=False: {"keys": [keys[provider.id].as_dict(private=False)]}


def mint(signer, iss, aud, **extra):
    now = int(time.time())
    claims = {"iss": iss, "aud": aud, "sub": "entity-uuid", "iat": now, "exp": now + 600, **extra}
    return jjwt.encode({"alg": "RS256", "kid": keys[signer].kid}, claims, keys[signer])


def accepts(tok):
    try:
        return auth.validate_token(tok) is not None, auth.resolve_token_provider(tok).id
    except Exception as e:
        return False, type(e).__name__


ok, who = accepts(mint("vault-workload", ID_ISS, WORKLOAD_AUD))
check("D1 identity token (iss /v1/identity/oidc) accepted by vault-workload", ok and who == "vault-workload", who)
ok, who = accepts(mint("vault", LAB_ISS, LAB_CLIENT, email="op@example.org", groups=["admin"]))
check("D2 lab id_token accepted as bearer by vault", ok and who == "vault", who)
check("D3 identity token with wrong aud refused", not accepts(mint("vault-workload", ID_ISS, LAB_CLIENT))[0])
check("D4 identity iss signed with lab key refused", not accepts(mint("vault", ID_ISS, WORKLOAD_AUD))[0])
check("D5 unknown issuer refused", not accepts(mint("vault-workload", "https://evil/", WORKLOAD_AUD))[0])

# --- E. Browser login reads groups from the id_token; access token not verified
from mlflow_oidc_auth.routers import auth as login  # noqa: E402
from mlflow_oidc_auth.group_patterns import admitting_rule  # noqa: E402

id_claims = {"iss": LAB_ISS, "sub": "u", "aud": LAB_CLIENT, "email": "op@example.org", "groups": ["admin", "developer"]}
check("E1 Vault id_token (email+groups) needs no UserInfo call", login._claims_the_login_lacks(id_claims, userinfo_groups=False) == [])
merged = login._merge_userinfo_claims({"sub": "u", "email": "e"}, {"sub": "u", "groups": ["admin"]}, userinfo_groups=False)
check("E2 groups are taken from the id_token only (UserInfo groups ignored by default)", "groups" not in merged)
check("E3 Vault group 'developer' passes the sign-in gate", admitting_rule(["developer"], config.OIDC_GROUP_NAME, config.OIDC_GROUP_NAME_PATTERN) is not None)
check("E4 no groups claim fails the sign-in gate", admitting_rule([], config.OIDC_GROUP_NAME, config.OIDC_GROUP_NAME_PATTERN) is None)

from mlflow_oidc_auth.middleware import auth_middleware as mw  # noqa: E402

src_session = inspect.getsource(mw.AuthMiddleware._authenticate_session)
src_bearer = inspect.getsource(mw.AuthMiddleware._authenticate_bearer_token)
check("E5 session auth never verifies a token as a JWT (opaque Vault access_token is fine)", "validate_token" not in src_session and "validate_token" in src_bearer)

# --- F. Fallback for workloads: plugin-issued access tokens over Basic auth --
from mlflow_oidc_auth.sqlalchemy_store import SqlAlchemyStore  # noqa: E402

check("F1 Basic auth password is a plugin-issued access token", "user_token_repo.authenticate" in inspect.getsource(SqlAlchemyStore.authenticate_user))

print()
print("RESULT:", "all checks passed" if not failures else f"{len(failures)} failed: {failures}")
sys.exit(1 if failures else 0)
