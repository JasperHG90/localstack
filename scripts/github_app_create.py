"""Create hermes's GitHub App from scripts/github_app_manifest.json.

GitHub has no API to create or install an App, so this runs the manifest flow
(https://docs.github.com/en/apps/sharing-github-apps/registering-a-github-app-from-a-manifest):

1. It serves a page on 127.0.0.1 that posts the manifest to GitHub. You open
   it and click Create.
2. GitHub sends the browser back with a one-time code. The script trades it
   (POST /app-manifests/{code}/conversions) for the App's id and private key,
   and writes both to Vault's `github/config`. The key goes nowhere else: not
   to disk, not to the terminal, not to Terraform state.
3. It prints the install link. You install the App on your personal account,
   all repositories, and GitHub sends the browser back with the installation
   id, which the script prints for `github_app_installation_id`.

Run it with your own Vault login (VAULT_ADDR, and VAULT_TOKEN or
~/.vault-token), after the infrastructure root has mounted `github/`:

    uv run python scripts/github_app_create.py [--name NAME] [--port PORT]
"""

import argparse
import html
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

MANIFEST = Path(__file__).with_name("github_app_manifest.json")
# Split so the detect-private-key hook does not read this line as a key.
PKCS1_HEADER = "-----BEGIN RSA " + "PRIVATE KEY-----"


def build_manifest(
    base: str, redirect_url: str, setup_url: str, name: str | None = None
) -> dict[str, Any]:
    manifest: dict[str, Any] = json.loads(base)
    if name:
        manifest["name"] = name
    manifest["redirect_url"] = redirect_url
    manifest["setup_url"] = setup_url
    return manifest


def convert(api_url: str, code: str) -> dict[str, Any]:
    """Trade the one-time code for the App. Returns the conversion response."""
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/app-manifests/{urllib.parse.quote(code)}/conversions",
        method="POST",
        headers={"Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        app: dict[str, Any] = json.load(resp)
        return app


def write_config(vault_addr: str, vault_token: str, app_id: int, pem: str) -> None:
    """Write the App id and PKCS1 key to github/config; the plugin refuses PKCS8."""
    if not pem.startswith(PKCS1_HEADER):
        raise ValueError("GitHub returned a key that is not PKCS1 PEM")
    req = urllib.request.Request(
        f"{vault_addr.rstrip('/')}/v1/github/config",
        data=json.dumps({"app_id": app_id, "prv_key": pem}).encode(),
        method="PUT",
        headers={"X-Vault-Token": vault_token, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30):
        pass


def vault_login() -> tuple[str, str]:
    addr = os.environ.get("VAULT_ADDR")
    if not addr:
        sys.exit("VAULT_ADDR is not set")
    token = os.environ.get("VAULT_TOKEN")
    if not token:
        path = Path.home() / ".vault-token"
        if not path.exists():
            sys.exit("no Vault token: set VAULT_TOKEN or log in with `vault login`")
        token = path.read_text().strip()
    return addr, token


def run(
    port: int,
    manifest_json: str,
    github_url: str,
    api_url: str,
    vault_addr: str,
    vault_token: str,
    out: Callable[[str], object] = print,
) -> int:
    """Serve the flow until GitHub hands back an installation id; return it."""
    state = secrets.token_urlsafe(16)
    base = f"http://127.0.0.1:{port}"
    manifest = build_manifest(manifest_json, f"{base}/created", f"{base}/installed")
    result: dict[str, Any] = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def reply(self, body: str, status: int = 200) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            url = urllib.parse.urlsplit(self.path)
            query = dict(urllib.parse.parse_qsl(url.query))
            if url.path == "/":
                action = f"{github_url.rstrip('/')}/settings/apps/new?state={state}"
                self.reply(
                    f'<form method="post" action="{html.escape(action)}">'
                    f'<input type="hidden" name="manifest" value="{html.escape(json.dumps(manifest))}">'
                    '<button type="submit">Create the GitHub App</button></form>'
                )
            elif url.path == "/created":
                if query.get("state") != state or "code" not in query:
                    self.reply("state does not match; start again", 400)
                    return
                app = convert(api_url, query["code"])
                write_config(vault_addr, vault_token, app["id"], app["pem"])
                result["slug"] = app["slug"]
                install = (
                    f"{github_url.rstrip('/')}/apps/{app['slug']}/installations/new"
                )
                out(
                    f"App {app['slug']} (id {app['id']}) created; its key is in Vault's github/config."
                )
                out(f"Install it on your personal account, all repositories: {install}")
                self.send_response(302)
                self.send_header("Location", install)
                self.end_headers()
            elif url.path == "/installed":
                if "installation_id" not in query:
                    self.reply("no installation_id in the request", 400)
                    return
                result["installation_id"] = int(query["installation_id"])
                self.reply("Installed. You can close this tab.")
            else:
                self.reply("not found", 404)

    server = HTTPServer(("127.0.0.1", port), Handler)
    out(f"Open {base}/ and click Create.")
    try:
        while "installation_id" not in result:
            server.handle_request()
    finally:
        server.server_close()
    out(f"installation id: {result['installation_id']}")
    out("Set github_app_installation_id to it and apply the infrastructure root.")
    installation_id: int = result["installation_id"]
    return installation_id


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--name", help="App name; GitHub needs it unique across all Apps"
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    vault_addr, vault_token = vault_login()
    manifest = MANIFEST.read_text()
    if args.name:
        manifest = json.dumps(build_manifest(manifest, "", "", args.name))
    run(
        args.port,
        manifest,
        "https://github.com",
        "https://api.github.com",
        vault_addr,
        vault_token,
    )


if __name__ == "__main__":
    main()
