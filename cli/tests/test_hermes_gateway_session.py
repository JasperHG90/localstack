"""Hermes's gateway provider plugin sends its session id in a header.

Loop tickets `llm-traces-sessions-agents` and `llm-spans-identity`. Bifrost
copies a dimension onto the chat span only when its name is outside its
reserved prefixes, which include `gen_ai.`. OpenObserve reads
`traceloop.association.properties.session_id` on that span into
`gen_ai_conversation_id`, which its Sessions view groups on
(spike:llm-spans-identity/1). In hermes-agent v0.23.4 the per-request place
for it is the second value `build_api_kwargs_extras` returns
(spike:llm-traces-sessions-agents/2). These tests take the plugin out of the
jobspec heredoc and load it against a stub
`providers` package.
"""

import re
import sys
import types
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HERMES_HCL = REPO_ROOT / "deployments" / "applications" / "services" / "hermes.hcl"
DESTINATION = "local/model-providers/agentgateway/__init__.py"
PROXY_PORT = "8093"
HEADER = "x-session-id"


def _plugin_source() -> str:
    hcl = HERMES_HCL.read_text()
    templates = re.findall(
        r"template \{\n\s*data = <<EOF\n(.*?)\nEOF\n\s*destination = \"([^\"]+)\"", hcl, re.S
    )
    [source] = [str(data) for data, destination in templates if destination == DESTINATION]
    return source.replace("${llm_proxy_port}", PROXY_PORT)


class _ProviderProfile:
    def __init__(self, **settings: Any) -> None:
        self.settings = settings

    def build_api_kwargs_extras(
        self, *, reasoning_config: dict[str, Any] | None = None, **context: Any
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        return {}, {}


@pytest.fixture
def profile(monkeypatch: pytest.MonkeyPatch) -> _ProviderProfile:
    registered: list[_ProviderProfile] = []
    providers = types.ModuleType("providers")
    vars(providers)["register_provider"] = registered.append
    base = types.ModuleType("providers.base")
    vars(base)["ProviderProfile"] = _ProviderProfile
    monkeypatch.setitem(sys.modules, "providers", providers)
    monkeypatch.setitem(sys.modules, "providers.base", base)
    exec(compile(_plugin_source(), DESTINATION, "exec"), {"__name__": "gateway_plugin"})
    [registered_profile] = registered
    assert isinstance(registered_profile, _ProviderProfile)
    return registered_profile


def test_plugin_survives_terraform_and_consul_template_rendering() -> None:
    source = _plugin_source()
    for marker in ("${", "%{", "{{"):
        assert marker not in source


def test_session_id_goes_out_as_the_traceloop_session_dim_header(profile: _ProviderProfile) -> None:
    top, extras = profile.build_api_kwargs_extras(
        reasoning_config=None, session_id="api-8e7c6ce9664ee5eb"
    )
    assert top == {}
    assert extras == {"extra_headers": {HEADER: "api-8e7c6ce9664ee5eb"}}


@pytest.mark.parametrize("context", [{}, {"session_id": None}, {"session_id": ""}])
def test_no_header_without_a_session_id(profile: _ProviderProfile, context: dict[str, Any]) -> None:
    assert profile.build_api_kwargs_extras(reasoning_config=None, **context) == ({}, {})


def test_profile_settings_are_unchanged(profile: _ProviderProfile) -> None:
    assert profile.settings == {
        "name": "agentgateway",
        "aliases": ("bifrost", "bifrost-gateway"),
        "display_name": "LLM Gateway",
        "description": "Self-hosted agentgateway LLM gateway (Ollama Cloud + Gemini)",
        "env_vars": ("AGENTGATEWAY_API_KEY",),
        "base_url": "http://127.0.0.1:8093/v1",
        "default_aux_model": "ollama/deepseek-v4.1-flash",
    }
