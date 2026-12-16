"""Mirrors oidc.tf: one key, one role per caller with a literal claim, read by one entity."""
from lib import *
import sys
vault("POST", "identity/oidc/config", {"issuer": "http://vault:8200"})
vault("POST", "sys/auth/userpass", {"type": "userpass"})
vault("POST", "identity/oidc/key/identity-tokens", {"allowed_client_ids": ["agentgateway", "openviking"], "rotation_period": "24h", "verification_ttl": "24h", "algorithm": "RS256"})
for role, aud, ttl in (("hermes", "agentgateway", "1h"), ("openobserve", "agentgateway", "1h"), ("ci-demo", "agentgateway", "1h"), ("short", "agentgateway", "5s"), ("stranger", "agentgateway", "1h"), ("wrong-aud", "openviking", "1h")):
    vault("POST", f"identity/oidc/role/{role}", {"key": "identity-tokens", "client_id": aud, "ttl": ttl, "template": json.dumps({"gateway_caller": "hermes" if role in ("short", "wrong-aud") else role})})
    vault("POST", f"sys/policies/acl/{role}", {"policy": f'path "identity/oidc/token/{role}" {{ capabilities = ["read"] }}'})
    vault("POST", f"auth/userpass/users/{role}", {"password": "x", "policies": role})
open("work/token/jwt", "w").write(mint("hermes", "hermes"))
