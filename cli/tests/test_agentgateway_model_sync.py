"""model_sync.py turns each provider's model list into agentgateway's config."""

import importlib.util
import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml

SERVICE = Path(__file__).parents[2] / "deployments/applications/services/agentgateway"
spec = importlib.util.spec_from_file_location("model_sync", SERVICE / "model_sync.py")
assert spec and spec.loader
model_sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model_sync)

BASE = {"llm": {"models": [{"name": "gemini/*"}], "policies": {"kept": True}}}


class _Provider:
    def __init__(self) -> None:
        self.models: list[Any] = [{"id": "big"}, {"id": "small:1b"}]
        self.up = True
        self.no_details: set[str] = set()
        self.cut_off = False
        self.slow_details = threading.Event()
        self.keys: list[str | None] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

            def _reply(self, body: Any, ok: bool = True) -> None:
                self.send_response(200 if outer.up and ok else 503)
                if outer.cut_off:
                    self.send_header("content-length", "9999")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def do_GET(self) -> None:
                outer.keys.append(self.headers.get("authorization"))
                self._reply({"object": "list", "data": outer.models})

            def do_POST(self) -> None:
                if outer.slow_details.is_set():
                    time.sleep(2)
                asked = json.loads(self.rfile.read(int(self.headers["content-length"])))
                self._reply(
                    {
                        "capabilities": ["completion", "tools", "vision"],
                        "model_info": {"invented.context_length": 4096},
                    },
                    ok=asked["model"] not in outer.no_details,
                )

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"


@pytest.fixture
def upstream() -> Iterator[_Provider]:
    provider = _Provider()
    yield provider
    provider.server.shutdown()
    provider.server.server_close()


def _providers(url: str, **extra: Any) -> dict[str, Any]:
    return {"demo": {"base_url": url, "keys": ["KEY_A"], "formats": ["completions"], **extra}}


def _sync(providers: dict[str, Any], found: dict[str, Any], out: Path) -> list[str]:
    away: list[str] = model_sync.sync(BASE, providers, found, out, list(providers))
    return away


def _read(out: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    config = json.loads((out / "gateway.json").read_text())
    return config, json.loads((out / "models.json").read_text())


def test_one_key_gives_one_callable_entry_per_listed_model(
    upstream: _Provider, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("KEY_A", "invented-secret")
    assert _sync(_providers(upstream.url), {}, tmp_path) == []
    config, _ = _read(tmp_path)
    assert [m["name"] for m in config["llm"]["models"]] == ["gemini/*", "demo/big", "demo/small:1b"]
    assert config["llm"]["virtualModels"] == []
    assert config["llm"]["policies"] == {"kept": True}
    assert config["llm"]["models"][2]["params"]["model"] == "small:1b"
    assert upstream.keys == ["Bearer invented-secret"]
    assert "invented-secret" not in (tmp_path / "gateway.json").read_text()


def test_two_keys_share_one_public_name(upstream: _Provider, tmp_path: Path) -> None:
    _sync(_providers(upstream.url, keys=["KEY_A", "KEY_B"]), {}, tmp_path)
    config, _ = _read(tmp_path)
    pool = [m for m in config["llm"]["models"] if m["name"].endswith("/big")]
    assert [m["params"]["apiKey"] for m in pool] == ["$KEY_A", "$KEY_B"]
    assert {m["visibility"] for m in pool} == {"internal"}
    public = config["llm"]["virtualModels"][0]
    assert public["name"] == "demo/big"
    assert [t["model"] for t in public["routing"]["failover"]["targets"]] == [
        m["name"] for m in pool
    ]


def test_context_comes_from_the_list_or_from_ollama(upstream: _Provider, tmp_path: Path) -> None:
    upstream.models = [{"id": "big", "context_length": 8192}, {"id": "plain"}]
    _sync(_providers(upstream.url), {}, tmp_path)
    models = _read(tmp_path)[1]["providers"]["demo"]["models"]
    assert models == {"big": {"limits": {"context": 8192}}, "plain": {}}

    _sync(_providers(upstream.url, details="ollama"), {}, tmp_path)
    plain = _read(tmp_path)[1]["providers"]["demo"]["models"]["plain"]
    assert plain["limits"] == {"context": 4096}
    assert plain["capabilities"] == {"toolCall": True, "reasoning": False}
    assert plain["modalities"]["input"] == ["text", "image"]


@pytest.mark.parametrize("failure", ["down", "empty", "cut off", "not objects"])
def test_a_failing_provider_keeps_its_models_and_asks_for_a_retry(
    upstream: _Provider, tmp_path: Path, failure: str
) -> None:
    found: dict[str, Any] = {}
    providers = _providers(upstream.url)
    assert _sync(providers, found, tmp_path) == []
    before = _read(tmp_path)
    upstream.up = failure != "down"
    upstream.cut_off = failure == "cut off"
    if failure == "empty":
        upstream.models = []
    if failure == "not objects":
        upstream.models = ["big"]
    assert _sync(providers, found, tmp_path) == ["demo"]
    assert _read(tmp_path) == before


def test_a_model_without_details_is_still_served(upstream: _Provider, tmp_path: Path) -> None:
    found: dict[str, Any] = {}
    providers = _providers(upstream.url, details="ollama")
    upstream.no_details = {"big"}
    assert _sync(providers, found, tmp_path) == []
    assert found["demo"]["big"] == {}
    assert found["demo"]["small:1b"]["limits"] == {"context": 4096}
    upstream.no_details = {"small:1b"}
    _sync(providers, found, tmp_path)
    assert found["demo"]["small:1b"]["limits"] == {"context": 4096}, "lost what it knew"


def test_a_hanging_details_route_is_given_up_on(
    upstream: _Provider, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(model_sync, "DETAILS_TIMEOUT", 0.1)
    upstream.slow_details.set()
    found: dict[str, Any] = {}
    started = time.monotonic()
    assert _sync(_providers(upstream.url, details="ollama"), found, tmp_path) == []
    assert time.monotonic() - started < 1.5
    assert found == {"demo": {"big": {}, "small:1b": {}}}


def test_an_unchanged_config_is_not_written_again(upstream: _Provider, tmp_path: Path) -> None:
    providers = _providers(upstream.url)
    _sync(providers, {}, tmp_path)
    before = (tmp_path / "gateway.json").stat().st_ino
    _sync(providers, {}, tmp_path)
    assert (tmp_path / "gateway.json").stat().st_ino == before


def _run_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, providers: dict[str, Any], once: str
) -> None:
    (tmp_path / "base.json").write_text(json.dumps(BASE))
    (tmp_path / "providers.json").write_text(json.dumps(providers))
    monkeypatch.setenv("BASE_CONFIG", str(tmp_path / "base.json"))
    monkeypatch.setenv("PROVIDERS", str(tmp_path / "providers.json"))
    monkeypatch.setenv("OUT_DIR", str(tmp_path))
    monkeypatch.setenv("ONCE", once)


def test_a_restart_remembers_the_models_of_a_provider_that_is_away(
    upstream: _Provider, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _run_env(monkeypatch, tmp_path, _providers(upstream.url, required=True), once="1")
    with pytest.raises(SystemExit) as first:
        model_sync.main()
    assert not first.value.code
    before = _read(tmp_path)
    assert len(before[0]["llm"]["models"]) == 3
    upstream.up = False
    with pytest.raises(SystemExit) as second:
        model_sync.main()
    assert not second.value.code
    assert _read(tmp_path) == before


def test_a_first_run_fails_only_without_a_required_providers_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dead = "http://127.0.0.1:1/v1"
    _run_env(monkeypatch, tmp_path, _providers(dead, required=True), once="1")
    with pytest.raises(SystemExit, match="no models from demo"):
        model_sync.main()
    _run_env(monkeypatch, tmp_path, _providers(dead), once="1")
    with pytest.raises(SystemExit) as optional:
        model_sync.main()
    assert not optional.value.code


def test_only_the_provider_that_is_away_is_asked_again_before_tomorrow(
    upstream: _Provider, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    providers = _providers("http://127.0.0.1:1/v1") | {"live": _providers(upstream.url)["demo"]}
    _run_env(monkeypatch, tmp_path, providers, once="")
    now = 0.0

    def sleep(seconds: float) -> None:
        nonlocal now
        now += seconds
        if now >= 2 * model_sync.DAY_SECONDS:
            raise KeyboardInterrupt

    monkeypatch.setattr(model_sync.time, "monotonic", lambda: now)
    monkeypatch.setattr(model_sync.time, "sleep", sleep)
    with pytest.raises(KeyboardInterrupt):
        model_sync.main()
    assert len(upstream.keys) == 2, "the live provider is asked once a day"


def test_one_dead_provider_does_not_stop_the_others(upstream: _Provider, tmp_path: Path) -> None:
    providers = _providers("http://127.0.0.1:1/v1") | {"live": _providers(upstream.url)["demo"]}
    assert _sync(providers, {}, tmp_path) == ["demo"]
    assert [m["name"] for m in _read(tmp_path)[0]["llm"]["models"]][1] == "live/big"


def test_every_provider_in_git_has_what_the_script_reads() -> None:
    providers = yaml.safe_load((SERVICE / "providers.yaml").read_text())
    for name, provider in providers.items():
        assert provider["base_url"].endswith("/v1"), name
        assert provider["keys"] and provider["formats"], name
        assert provider.get("details") in (None, "ollama"), name


def test_providers_of_openobserves_decision_models_take_the_decisions_format() -> None:
    providers = yaml.safe_load((SERVICE / "providers.yaml").read_text())
    decisions = json.loads(
        (SERVICE.parents[1] / "openobserve/providers/agentgateway_decisions.json").read_text()
    )
    names = {model.split("/")[0] for model in decisions["availableModels"]} & set(providers)
    assert names == {"local", "ollama"}
    for name in names:
        assert "systemOne" in providers[name]["formats"], name
