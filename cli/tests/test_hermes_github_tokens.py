"""Hermes's GitHub credential: hourly App tokens minted by Vault.

The refresher and the App creation script run against fake Vault and GitHub
servers on 127.0.0.1. The Terraform, Ansible and jobspec checks read the files.
"""

import datetime
import importlib.util
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
HERMES_DIR = REPO_ROOT / "deployments" / "applications" / "services" / "hermes"
JOBSPEC = REPO_ROOT / "deployments" / "applications" / "services" / "hermes.hcl"
SERVICES_TF = REPO_ROOT / "deployments" / "applications" / "services.tf"
MACHINE_ROLES = REPO_ROOT / "deployments" / "infrastructure" / "machine_roles.tf"
INFRA_VARS = REPO_ROOT / "deployments" / "infrastructure" / "variables.tf"
VAULT_ROLE = REPO_ROOT / "bootstrap" / "roles" / "vault_server"
GROUP_VARS = REPO_ROOT / "bootstrap" / "inventory" / "group_vars" / "all.yml"

VAULT_TOKEN = "hvs.refresher-vault-token-must-not-leak"
# Built from parts so the detect-private-key hook does not read this as a key.
PEM_LABEL = "RSA " + "PRIVATE KEY"
FAKE_PEM = f"-----BEGIN {PEM_LABEL}-----\nMIIEfakekeybody\n-----END {PEM_LABEL}-----\n"


def load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port: int = s.getsockname()[1]
        return port


def serve(handler_cls: type[BaseHTTPRequestHandler]) -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"


def search(pattern: str, text: str, flags: int = 0) -> str:
    match = re.search(pattern, text, flags)
    assert match, f"{pattern!r} not found"
    return match.group(1)


class Quiet(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


class FakeVault:
    """Mints GitHub tokens that live `life` seconds; `down` makes reads fail."""

    def __init__(self, life: float) -> None:
        self.life = life
        self.down = False
        self.minted = 0
        fake = self

        class Handler(Quiet):
            def do_GET(self) -> None:
                if fake.down:
                    self.send_response(503)
                    self.end_headers()
                    return
                assert self.headers["X-Vault-Token"] == VAULT_TOKEN
                assert self.path == "/v1/github/token/hermes"
                fake.minted += 1
                expires = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
                    seconds=fake.life
                )
                body = json.dumps(
                    {
                        "lease_duration": fake.life,
                        "data": {
                            "token": f"ghs_fake{fake.minted:04d}",
                            "expires_at": expires.isoformat().replace("+00:00", "Z"),
                        },
                    }
                ).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

        self.url = serve(Handler)


def start_refresher(
    tmp_path: Path, vault: FakeVault, margin: float, poll: float = 0.2
) -> tuple[Path, dict[str, float], threading.Thread]:
    refresher = load("github_token_refresher", HERMES_DIR / "github_token_refresher.py")
    token_file = tmp_path / "vault_token"
    token_file.write_text(VAULT_TOKEN + "\n")
    shared = tmp_path / "alloc"
    shared.mkdir()
    dest = shared / "github-token"
    expiries: dict[str, float] = {}
    real_mint = refresher.mint

    def mint(*args: Any) -> tuple[str, float]:
        token, expiry = real_mint(*args)
        expiries[token] = expiry
        return token, expiry

    setattr(refresher, "mint", mint)
    thread = threading.Thread(
        target=refresher.run,
        kwargs=dict(
            addr=vault.url,
            token_file=str(token_file),
            path="github/token/hermes",
            dest=str(dest),
            margin=margin,
            poll=poll,
            timeout=1,
            mode=0o644,
        ),
        daemon=True,
    )
    thread.start()
    return dest, expiries, thread


def wait_for(path: Path, timeout: float = 5) -> None:
    end = time.time() + timeout
    while not path.exists():
        assert time.time() < end, f"{path} never appeared"
        time.sleep(0.05)


def test_refresher_keeps_margin(tmp_path: Path) -> None:
    vault = FakeVault(life=6)
    dest, expiries, _ = start_refresher(tmp_path, vault, margin=3)
    wait_for(dest)
    samples = []
    end = time.time() + 10
    while time.time() < end:
        text = dest.read_text()
        assert re.fullmatch(r"ghs_fake\d{4}\n", text), f"partial or wrong file: {text!r}"
        token = text.strip()
        left = expiries[token] - time.time()
        # One poll (0.2 s) plus scheduling slack below the margin, never more.
        assert left >= 3 - 1.0, f"{token} had {left:.2f}s left, under the margin"
        samples.append(token)
        time.sleep(0.05)
    assert len(set(samples)) >= 3, "the refresher did not rotate the token"
    leftovers = [p.name for p in dest.parent.iterdir() if p.name != "github-token"]
    assert leftovers == [], f"temp files left behind: {leftovers}"


def test_refresher_survives_vault_outage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    vault = FakeVault(life=8)
    dest, _, thread = start_refresher(tmp_path, vault, margin=4)
    wait_for(dest)
    vault.down = True
    before = dest.read_text()
    end = time.time() + 5
    while time.time() < end:
        assert dest.read_text() == before, "the file changed or emptied while Vault was down"
        time.sleep(0.05)
    assert thread.is_alive(), "the refresher stopped on a Vault error"
    vault.down = False
    end = time.time() + 3
    while dest.read_text() == before:
        assert time.time() < end, "no new token after Vault came back"
        time.sleep(0.05)
    out = capsys.readouterr()
    assert VAULT_TOKEN not in dest.read_text()
    assert VAULT_TOKEN not in out.out + out.err
    assert "ghs_fake" not in out.out + out.err, "a GitHub token reached the log"
    assert "mint failed" in out.err


def test_refresher_retries_a_failed_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    refresher = load("github_token_refresher", HERMES_DIR / "github_token_refresher.py")
    real_write = refresher.write_atomic
    calls = []

    def flaky_write(*args: Any) -> None:
        calls.append(args)
        if len(calls) == 1:
            raise OSError("disk full")
        real_write(*args)

    monkeypatch.setattr(refresher, "write_atomic", flaky_write)
    token_file = tmp_path / "vault_token"
    token_file.write_text(VAULT_TOKEN)
    dest = tmp_path / "github-token"
    vault = FakeVault(life=600)
    threading.Thread(
        target=refresher.run,
        kwargs=dict(
            addr=vault.url,
            token_file=str(token_file),
            path="github/token/hermes",
            dest=str(dest),
            margin=300,
            poll=0.2,
            timeout=1,
            mode=0o644,
        ),
        daemon=True,
    ).start()
    # A failed write must not count as a fresh token: the next poll mints again.
    wait_for(dest, timeout=3)
    assert len(calls) == 2


class FakeGitHub:
    def __init__(self) -> None:
        self.codes: list[str] = []
        fake = self

        class Handler(Quiet):
            def do_POST(self) -> None:
                fake.codes.append(self.path.split("/")[2])
                body = json.dumps(
                    {
                        "id": 4242,
                        "slug": "localstack-hermes",
                        "pem": FAKE_PEM,
                        "client_secret": "secret",
                        "webhook_secret": None,
                    }
                ).encode()
                self.send_response(201)
                self.end_headers()
                self.wfile.write(body)

        self.url = serve(Handler)


class RecordingVault:
    def __init__(self) -> None:
        self.writes: list[tuple[str, str, Any]] = []
        fake = self

        class Handler(Quiet):
            def do_PUT(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                fake.writes.append((self.path, self.headers["X-Vault-Token"], json.loads(body)))
                self.send_response(204)
                self.end_headers()

        self.url = serve(Handler)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any) -> None:
        return None


def test_app_create_key_only_to_vault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    script = load("github_app_create", REPO_ROOT / "scripts" / "github_app_create.py")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    github, vault = FakeGitHub(), RecordingVault()
    port = free_port()
    lines: list[str] = []
    result: dict[str, int] = {}
    manifest = (REPO_ROOT / "scripts" / "github_app_manifest.json").read_text()

    def flow() -> None:
        result["id"] = script.run(
            port, manifest, github.url, github.url, vault.url, "hvs.operator", out=lines.append
        )

    thread = threading.Thread(target=flow, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    page = ""
    for _ in range(50):
        try:
            page = urllib.request.urlopen(f"{base}/", timeout=2).read().decode()
            break
        except OSError:
            time.sleep(0.1)
    state = search(r"state=([\w-]+)", page)
    assert "contents" in page and "redirect_url" in page

    opener = urllib.request.build_opener(NoRedirect)
    with pytest.raises(urllib.error.HTTPError) as redirect:
        opener.open(f"{base}/created?code=one-time&state={state}", timeout=5)
    assert redirect.value.code == 302
    assert redirect.value.headers["Location"].endswith("/apps/localstack-hermes/installations/new")
    urllib.request.urlopen(f"{base}/installed?installation_id=77&setup_action=install", timeout=5)
    thread.join(5)

    assert result["id"] == 77
    assert github.codes == ["one-time"]
    assert vault.writes == [
        ("/v1/github/config", "hvs.operator", {"app_id": 4242, "prv_key": FAKE_PEM})
    ]
    captured = capfd.readouterr()
    shown = "\n".join(lines) + captured.out + captured.err
    assert "MIIEfakekeybody" not in shown, "the private key reached the terminal"
    assert any("installations/new" in line for line in lines)
    assert any("77" in line for line in lines)
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert "MIIEfakekeybody" not in path.read_text(errors="ignore"), (
                f"key written to {path}"
            )


def test_app_create_refuses_pkcs8() -> None:
    script = load("github_app_create", REPO_ROOT / "scripts" / "github_app_create.py")
    with pytest.raises(ValueError):
        script.write_config("http://127.0.0.1:1", "t", 1, "-----BEGIN " + "PRIVATE KEY-----\nx\n")


def test_app_manifest_webhook_has_a_url() -> None:
    # GitHub refuses a manifest whose hook_attributes lacks a url, even with
    # active false: 'Error "url" wasn't supplied.' Leaving the block out means
    # no webhook.
    manifest = json.loads((REPO_ROOT / "scripts" / "github_app_manifest.json").read_text())
    hook = manifest.get("hook_attributes")
    assert hook is None or hook.get("url"), "hook_attributes needs a url"


def block(text: str, opener: str) -> str:
    """The text from `opener` to its closing brace, skipping heredoc bodies."""
    start = text.index(opener)
    depth = 0
    heredoc = None
    out = []
    for line in text[start:].splitlines(keepends=True):
        out.append(line)
        if heredoc:
            if line.strip() == heredoc:
                heredoc = None
            continue
        marker = re.search(r"<<-?(\w+)\s*$", line)
        if marker:
            heredoc = marker.group(1)
        depth += line.count("{") - line.count("}")
        if depth == 0:
            return "".join(out)
    raise AssertionError(f"{opener} not closed")


def test_jobspec_reads_token_file() -> None:
    spec = JOBSPEC.read_text()
    services = SERVICES_TF.read_text()
    config = yaml.safe_load((HERMES_DIR / "config.yaml").read_text().replace("$${", "${"))

    refresher = block(spec, 'task "github-token-refresher" {')
    assert re.search(r'hook\s*=\s*"prestart"', refresher)
    assert re.search(r"sidecar\s*=\s*true", refresher)
    assert re.search(r'role\s*=\s*"hermes-github"', refresher)
    assert "${github_token_refresher_script}" in refresher
    assert re.search(r'GH_VAULT_PATH\s*=\s*"github/token/hermes"', refresher)
    assert re.search(r'GH_TOKEN_FILE\s*=\s*"\$\{github_token_file\}"', refresher)

    assert "default/hermes/github" not in spec + services
    assert "github_secret" not in spec + services
    assert "GITHUB_PERSONAL_ACCESS_TOKEN=" not in spec
    assert "GH_TOKEN=" not in spec

    token_file = search(r'github_token_file\s*=\s*"([^"]+)"', services)
    assert token_file.startswith("/alloc/")
    assert 'file("${path.module}/services/hermes/github_token_refresher.py")' in services
    assert 'file("${path.module}/services/hermes/gitconfig")' in services

    hermes = block(spec, 'task "hermes" {')
    assert "local/gitconfig:/etc/gitconfig:ro" in hermes
    assert "${gitconfig}" in hermes
    gitconfig = (HERMES_DIR / "gitconfig").read_text()
    assert '[credential "https://github.com"]' in gitconfig
    assert "username = x-access-token" in gitconfig
    assert f"password=$(cat {token_file})" in gitconfig

    # templatefile unescapes only $${; a $$( would reach sh as the PID.
    assert "$$(" not in (HERMES_DIR / "config.yaml").read_text()
    github = config["mcp_servers"]["github"]
    assert github["command"] == "sh"
    assert f"$(cat {token_file})" in github["args"][-1]
    assert "exec npx -y @modelcontextprotocol/server-github" in github["args"][-1]
    assert "env" not in github
    # The file always holds 20 minutes; a respawn every 15 keeps the server's copy live.
    assert 0 < github["max_lifetime_seconds"] < 1200
    for section in ("terminal", "code_execution"):
        passthrough = config[section]["env_passthrough"]
        assert "GH_TOKEN" not in passthrough
        assert "GITHUB_PERSONAL_ACCESS_TOKEN" not in passthrough


def resource(tf: str, kind: str, name: str) -> str:
    return block(tf, f'resource "{kind}" "{name}" {{')


def test_terraform_scopes_github_tokens() -> None:
    tf = MACHINE_ROLES.read_text()

    permset = resource(tf, "vault_generic_endpoint", "github_permissionset_hermes")
    assert 'path                 = "${vault_mount.github.path}/permissionset/hermes"' in permset
    perms = dict(re.findall(r"(\w+)\s*=\s*\"(read|write)\"", permset))
    assert perms == {
        "contents": "write",
        "pull_requests": "write",
        "actions": "write",
        "issues": "write",
        "metadata": "read",
    }
    assert "installation_id = var.github_app_installation_id" in permset

    policy = resource(tf, "vault_policy", "github_token_hermes")
    assert re.findall(r'path\s+"([^"]+)"', policy) == ["github/token/hermes"]

    role = resource(tf, "vault_jwt_auth_backend_role", "hermes_github")
    assert 'backend   = "jwt-nomad"' in role
    assert 'nomad_job_id    = "hermes"' in role
    assert 'nomad_task      = "github-token-refresher"' in role
    assert re.search(r"token_policies\s*=\s*\[vault_policy\.github_token_hermes\[0\]\.name\]", role)

    # No other policy in either root grants a github/ path.
    for root in ("infrastructure", "applications"):
        for path in (REPO_ROOT / "deployments" / root).glob("*.tf"):
            for match in re.findall(r'path\s+"(github/[^"]*)"', path.read_text()):
                assert match == "github/token/hermes", f"{path.name} grants {match}"

    mount = resource(tf, "vault_mount", "github")
    assert "lease" not in mount, "a lease cap revokes tokens at GitHub early"


def test_ansible_installs_pinned_plugin() -> None:
    config = (VAULT_ROLE / "templates" / "vault.hcl.j2").read_text()
    plugin_dir = search(r'^plugin_directory\s*=\s*"([^"]+)"', config, re.M)

    tasks = yaml.safe_load((VAULT_ROLE / "tasks" / "main.yml").read_text())
    names = [t["name"] for t in tasks]
    install = next(t for t in tasks if "ansible.builtin.get_url" in t)
    get_url = install["ansible.builtin.get_url"]
    assert get_url["dest"] == f"{plugin_dir}/vault-plugin-secrets-github"
    assert get_url["checksum"] == "sha256:{{ vault_github_plugin.sha256 }}"
    assert "{{ vault_github_plugin.version }}" in get_url["url"]
    assert names.index(install["name"]) < names.index("Template Vault configuration")

    pin = yaml.safe_load(GROUP_VARS.read_text())["vault_github_plugin"]
    assert re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])

    # Terraform registers the binary by the same checksum and version.
    tf_default = search(
        r'variable "vault_github_plugin_sha256" \{.*?default\s*=\s*"([0-9a-f]{64})"',
        INFRA_VARS.read_text(),
        re.S,
    )
    assert tf_default == pin["sha256"]
    plugin = resource(MACHINE_ROLES.read_text(), "vault_plugin", "github")
    assert "sha256  = var.vault_github_plugin_sha256" in plugin
    assert f'version = "{pin["version"]}"' in plugin
