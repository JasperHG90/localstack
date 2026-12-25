"""Read-only check: does object_store 0.14.2's WebIdentity flow work at
SeaweedFS STS through https://s3.lab.orangecluster.nl?

Mints the operator's local-ov-sync Vault identity token, writes it to a file,
and runs a Rust probe built against object_store =0.14.2 with only AWS_* web
identity env set (no static keys). The probe only GETs and LISTs: no writes.
"""

import base64
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import urllib.request

SCRATCH = "/tmp/claude-1000/s/257606435861/scratchpad/spike-sts"
PROBE = f"{SCRATCH}/probe/target/release/probe"
LOCALSTACK = "/home/vscode/workspace/cli/.venv/bin/localstack"
ENDPOINT = "https://s3.lab.orangecluster.nl"
ROLE = "local-ov-sync"


def vault_env() -> tuple[str, str]:
    addr = os.environ.get("VAULT_ADDR", "http://192.168.2.30:8200")
    token = os.environ.get("VAULT_TOKEN")
    if not token:
        out = subprocess.run([LOCALSTACK, "env"], capture_output=True, text=True, check=True).stdout
        token = re.search(r"VAULT_TOKEN=(\S+)", out).group(1).strip("'\"")
    return addr, token


def main() -> int:
    addr, vtoken = vault_env()
    req = urllib.request.Request(f"{addr}/v1/identity/oidc/token/{ROLE}")
    req.add_header("X-Vault-Token", vtoken)
    with urllib.request.urlopen(req, timeout=10) as r:
        jwt = json.load(r)["data"]["token"]
    payload = jwt.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    print("token claims:", {k: claims.get(k) for k in ("iss", "aud", "local_ov_sync")})

    with tempfile.NamedTemporaryFile("w", dir=SCRATCH, delete=False) as f:
        f.write(jwt)
        token_file = f.name
    os.chmod(token_file, 0o600)
    env = {
        "PATH": "/usr/bin:/bin",
        "AWS_WEB_IDENTITY_TOKEN_FILE": token_file,
        "AWS_ROLE_ARN": f"arn:aws:iam::role/{ROLE}",
        "AWS_ROLE_SESSION_NAME": "spike-mlflow-to-openobserve",
        "AWS_ENDPOINT_URL_STS": ENDPOINT,
        "AWS_ENDPOINT": ENDPOINT,
        "AWS_BUCKET": "ov-sync",
        "AWS_REGION": "us-east-1",
        "RUST_LOG": "object_store=debug",
        "PROBE_INSIDE": f"JasperHG90/local/__spike_missing_{secrets.token_hex(4)}",
        "PROBE_OUTSIDE": f"a/x/__spike_missing_{secrets.token_hex(4)}",
        "PROBE_LIST": "JasperHG90/local",
    }
    print("env:", {k: v for k, v in env.items() if k != "PATH"})
    try:
        return subprocess.run([PROBE], env=env).returncode
    finally:
        os.unlink(token_file)


if __name__ == "__main__":
    sys.exit(main())
