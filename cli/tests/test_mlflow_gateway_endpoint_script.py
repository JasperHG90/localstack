"""scripts/mlflow_gateway_endpoint.sh against a fake MLflow gateway API.

Eval row r2 of loop ticket `mlflow-gateway-endpoint`: the script creates the
`bifrost` secret, model definition and endpoint when absent, updates them when
present, deletes them on destroy, and never prints the token or the key.

The fake answers like MLflow 3.18 (spike:mlflow-bifrost/3): list by kind, ids
in JSON bodies, and 403 on a get by a missing name, which the script must not
rely on. A stub `vault` on PATH hands out the bearer.
"""

import json
import os
import shutil
import subprocess
import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "mlflow_gateway_endpoint.sh"
PREFIX = "/api/3.0/mlflow/gateway/"
TOKEN = "eyJ-fake-identity-token-" + "t" * 40
KEY = "sk-bf-fake-bifrost-key-" + "k" * 40
ROLE = "mlflow-terraform"

# kind: (list key, response key, id field, name field)
KINDS = {
    "secrets": ("secrets", "secret", "secret_id", "secret_name"),
    "model-definitions": ("model_definitions", "model_definition", "model_definition_id", "name"),
    "endpoints": ("endpoints", "endpoint", "endpoint_id", "name"),
}

pytestmark = pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("sh", "curl", "jq")),
    reason="the script needs sh, curl and jq",
)


@dataclass
class Gateway:
    objects: dict[str, dict[str, dict[str, Any]]] = field(
        default_factory=lambda: {kind: {} for kind in KINDS}
    )
    calls: list[tuple[str, str]] = field(default_factory=list)
    auth: list[str | None] = field(default_factory=list)
    fail: str | None = None

    def named(self, kind: str, name: str) -> list[dict[str, Any]]:
        name_field = KINDS[kind][3]
        return [o for o in self.objects[kind].values() if o[name_field] == name]


def _handler(gateway: Gateway) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _reply(self, status: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _handle(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            gateway.auth.append(self.headers.get("Authorization"))
            if not self.path.startswith(PREFIX):
                return self._reply(404, {"error_code": "ENDPOINT_NOT_FOUND"})
            kind, _, action = self.path[len(PREFIX) :].partition("/")
            gateway.calls.append((self.command, f"{kind}/{action}"))
            if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                return self._reply(401, {"error_code": "UNAUTHENTICATED"})
            if gateway.fail == f"{kind}/{action}":
                return self._reply(500, {"error_code": "INTERNAL_ERROR", "message": "boom"})
            items, single, id_field, name_field = KINDS[kind]
            store = gateway.objects[kind]
            if (self.command, action) == ("GET", "list"):
                return self._reply(200, {items: list(store.values())})
            if (self.command, action) == ("POST", "create"):
                if gateway.named(kind, body[name_field]):
                    return self._reply(400, {"error_code": "RESOURCE_ALREADY_EXISTS"})
                obj = {**body, id_field: f"{kind[0]}-{uuid.uuid4().hex}"}
                store[obj[id_field]] = obj
                return self._reply(200, {single: obj})
            if (self.command, action) == ("POST", "update"):
                store[body[id_field]].update(body)
                return self._reply(200, {single: store[body[id_field]]})
            if (self.command, action) == ("DELETE", "delete"):
                store.pop(body[id_field])
                return self._reply(200, {})
            return self._reply(404, {"error_code": "ENDPOINT_NOT_FOUND"})

        do_GET = do_POST = do_DELETE = _handle

        def log_message(self, *args: Any) -> None:
            pass

    return Handler


@pytest.fixture
def gateway() -> Iterator[tuple[Gateway, str]]:
    state = Gateway()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def vault_bin(tmp_path: Path) -> Path:
    """A `vault` that mints TOKEN for `read -field=token identity/oidc/token/<ROLE>` only."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "vault"
    stub.write_text(
        "#!/bin/sh\n"
        f'echo "$*" >> "{tmp_path}/vault.log"\n'
        f'[ "$*" = "read -field=token identity/oidc/token/{ROLE}" ] || exit 1\n'
        f"printf '%s' '{TOKEN}'\n"
    )
    stub.chmod(0o755)
    return bin_dir


def _run(
    mode: str,
    url: str,
    vault_bin: Path,
    model: str = "ollama/deepseek-v4.1-flash",
    role: str = ROLE,
    key: str = KEY,
) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": f"{vault_bin}{os.pathsep}{os.environ['PATH']}",
        "MLFLOW_URL": url,
        "TOKEN_ROLE": role,
        "GATEWAY_NAME": "bifrost",
        "GATEWAY_MODEL": model,
        "GATEWAY_API_BASE": "http://192.168.2.50:8080/v1",
        "BIFROST_API_KEY": key,
    }
    return subprocess.run(
        ["sh", str(SCRIPT), mode], env=env, capture_output=True, text=True, timeout=60
    )


def _assert_quiet(result: subprocess.CompletedProcess[str]) -> None:
    out = result.stdout + result.stderr
    assert TOKEN not in out, "the script printed the bearer token"
    assert KEY not in out, "the script printed the Bifrost key"


def _one_each(state: Gateway) -> dict[str, dict[str, Any]]:
    found = {kind: state.named(kind, "bifrost") for kind in KINDS}
    assert all(len(objs) == 1 for objs in found.values()), found
    return {kind: objs[0] for kind, objs in found.items()}


def test_create_makes_all_three_objects(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    result = _run("create", url, vault_bin)
    assert result.returncode == 0, result.stderr
    _assert_quiet(result)
    made = _one_each(state)
    secret, model, endpoint = made["secrets"], made["model-definitions"], made["endpoints"]
    assert secret["provider"] == "openai"
    assert secret["secret_value"] == {"api_key": KEY}
    assert secret["auth_config"] == {"api_base": "http://192.168.2.50:8080/v1"}
    assert model["secret_id"] == secret["secret_id"]
    assert (model["provider"], model["model_name"]) == ("openai", "ollama/deepseek-v4.1-flash")
    assert endpoint["model_configs"] == [
        {
            "model_definition_id": model["model_definition_id"],
            "linkage_type": "PRIMARY",
            "weight": 1,
        }
    ]
    assert set(state.auth) == {f"Bearer {TOKEN}"}
    assert ("GET", "endpoints/get") not in state.calls, "a get by missing name answers 403"


def test_second_run_updates_in_place(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    assert _run("create", url, vault_bin).returncode == 0
    first = {kind: dict(obj) for kind, obj in _one_each(state).items()}
    state.calls.clear()
    result = _run("create", url, vault_bin)
    assert result.returncode == 0, result.stderr
    _assert_quiet(result)
    assert _one_each(state) == first
    assert not [c for c in state.calls if c[1].endswith("/create")], state.calls
    assert {c for c in state.calls if c[1].endswith("/update")} == {
        ("POST", f"{kind}/update") for kind in KINDS
    }


def test_changed_model_is_updated(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    assert _run("create", url, vault_bin).returncode == 0
    before = _one_each(state)["model-definitions"]["model_definition_id"]
    result = _run("create", url, vault_bin, model="ollama/gemma4:31b")
    assert result.returncode == 0, result.stderr
    model = _one_each(state)["model-definitions"]
    assert (model["model_definition_id"], model["model_name"]) == (before, "ollama/gemma4:31b")


def test_rotated_key_is_written_to_the_existing_secret(
    gateway: tuple[Gateway, str], vault_bin: Path
) -> None:
    state, url = gateway
    assert _run("create", url, vault_bin).returncode == 0
    before = _one_each(state)["secrets"]["secret_id"]
    rotated = KEY + "-rotated"
    result = _run("create", url, vault_bin, key=rotated)
    assert result.returncode == 0, result.stderr
    assert rotated not in result.stdout + result.stderr
    secret = _one_each(state)["secrets"]
    assert (secret["secret_id"], secret["secret_value"]) == (before, {"api_key": rotated})


def test_destroy_removes_everything_in_order(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    assert _run("create", url, vault_bin).returncode == 0
    state.calls.clear()
    result = _run("destroy", url, vault_bin)
    assert result.returncode == 0, result.stderr
    _assert_quiet(result)
    assert all(not objs for objs in state.objects.values()), state.objects
    deletes = [path for method, path in state.calls if method == "DELETE"]
    assert deletes == ["endpoints/delete", "model-definitions/delete", "secrets/delete"]


def test_destroy_with_nothing_there_succeeds(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    result = _run("destroy", url, vault_bin)
    assert result.returncode == 0, result.stderr
    assert not [c for c in state.calls if c[0] == "DELETE"]


def test_http_error_fails_without_leaking(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    state.fail = "model-definitions/create"
    result = _run("create", url, vault_bin)
    assert result.returncode != 0
    assert "HTTP 500" in result.stderr
    _assert_quiet(result)
    assert not state.objects["endpoints"], "the script went on past a failed call"


def test_a_failed_list_does_not_create_a_duplicate(
    gateway: tuple[Gateway, str], vault_bin: Path
) -> None:
    state, url = gateway
    assert _run("create", url, vault_bin).returncode == 0
    state.fail = "model-definitions/list"
    result = _run("create", url, vault_bin)
    assert result.returncode != 0
    assert len(state.named("model-definitions", "bifrost")) == 1


def test_vault_refusal_stops_before_any_call(gateway: tuple[Gateway, str], vault_bin: Path) -> None:
    state, url = gateway
    result = _run("create", url, vault_bin, role="someone-else")
    assert result.returncode != 0
    assert not state.calls
