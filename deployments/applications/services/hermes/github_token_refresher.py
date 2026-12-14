"""Keep a GitHub App installation token in a file, minted by Vault.

Reads GH_VAULT_PATH (default github/token/hermes) from VAULT_ADDR with the
Vault token in VAULT_TOKEN_FILE, re-read on every call because Nomad renews
and may replace it. Writes only the GitHub token, atomically, to GH_TOKEN_FILE.
It mints a new one whenever the file's token has under GH_MARGIN_SECONDS
left, so the file always holds a token with at least that much life.

Traps: each read of the Vault path is a non-renewable lease that Vault revokes
at GitHub when it ends, so the lease settings must stay at their defaults
(spike:hermes-github-app-tokens/6). A failed read leaves the file as it is and
retries; it never empties the file. Stdlib only: runs in python:3.13-alpine.
"""

import datetime
import json
import os
import sys
import tempfile
import time
import urllib.request


def log(msg):
    print(f"github-token-refresher: {msg}", file=sys.stderr, flush=True)


def mint(addr, token_file, path, timeout):
    """Read a new token from Vault; return (github_token, expires_at_epoch)."""
    with open(token_file) as f:
        vault_token = f.read().strip()
    req = urllib.request.Request(f"{addr.rstrip('/')}/v1/{path}",
                                 headers={"X-Vault-Token": vault_token})
    sent = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.load(resp)
    data = body["data"]
    expires_at = data.get("expires_at")
    if expires_at:
        expiry = datetime.datetime.fromisoformat(expires_at.replace("Z", "+00:00")).timestamp()
    else:
        expiry = sent + body["lease_duration"]
    return data["token"], expiry


def write_atomic(dest, text, mode):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest) or ".", prefix=".gh-token-")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    except BaseException:
        os.unlink(tmp)
        raise


def run(addr, token_file, path, dest, margin, poll, timeout, mode):
    expiry = 0.0
    while True:
        left = expiry - time.time()
        if left < margin:
            try:
                gh_token, new_expiry = mint(addr, token_file, path, timeout)
                write_atomic(dest, gh_token + "\n", mode)
                expiry = new_expiry
                left = expiry - time.time()
                log(f"wrote a new token, {left:.0f}s to live")
            except Exception as e:  # keep the old file, retry next poll
                log(f"mint failed, keeping the current file ({left:.0f}s left): {type(e).__name__}: {e}")
                time.sleep(poll)
                continue
        time.sleep(max(1.0, min(poll, left - margin)))


def main():
    env = os.environ
    run(addr=env.get("VAULT_ADDR", "http://127.0.0.1:8200"),
        token_file=env.get("VAULT_TOKEN_FILE", "/secrets/vault_token"),
        path=env.get("GH_VAULT_PATH", "github/token/hermes"),
        dest=env["GH_TOKEN_FILE"],
        margin=float(env.get("GH_MARGIN_SECONDS", "1200")),
        poll=float(env.get("GH_POLL_SECONDS", "30")),
        timeout=float(env.get("GH_VAULT_TIMEOUT_SECONDS", "10")),
        mode=int(env.get("GH_TOKEN_FILE_MODE", "0644"), 8))


if __name__ == "__main__":
    main()
