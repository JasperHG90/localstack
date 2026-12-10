"""Bifrost sends gen_ai spans for every proxied call to the Alloy on its node.

The assertions read the config.json heredoc in services/bifrost.hcl, which
Nomad renders into the running gateway. The plugin entry must stay present
with enabled true: Bifrost keeps plugin state in its Postgres store, so
deleting the entry leaves the stored plugin running, and only enabled false
turns it off.
"""

import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
JOBSPEC = REPO_ROOT / "deployments" / "applications" / "services" / "bifrost.hcl"

# Alloy's OTLP gRPC receiver, bound to loopback on every node (alloy.hcl).
ALLOY_GRPC = "127.0.0.1:4319"


def _config() -> dict[str, Any]:
    text = JOBSPEC.read_text()
    body = next(
        h for h in re.findall(r"<<EOF\n(.*?)\nEOF", text, flags=re.S) if h.startswith("{\n")
    )
    config: dict[str, Any] = json.loads(re.sub(r"\$\{[a-z_]+\}", "templated", body))
    return config


def _otel() -> dict[str, Any]:
    entries = [p for p in _config().get("plugins", []) if p.get("name") == "otel"]
    assert len(entries) == 1, f"want one otel plugins entry, found {len(entries)}"
    entry: dict[str, Any] = entries[0]
    return entry


def test_otel_plugin_enabled_and_pointed_at_alloy() -> None:
    entry = _otel()
    assert entry["enabled"] is True
    config = entry["config"]
    assert config["protocol"] == "grpc"
    assert config["collector_url"] == ALLOY_GRPC
    assert config["service_name"] == "bifrost"
    assert config["trace_type"] == "genai_extension"


def test_otel_drops_hook_spans_and_root_content() -> None:
    config = _otel()["config"]
    assert config["plugin_span_filter"] == {"mode": "include", "plugins": []}
    assert config["disable_root_span_content"] is True


def test_bifrost_on_host_network() -> None:
    # Alloy's receiver listens on loopback only, so Bifrost must share the
    # host's network namespace to reach it.
    assert re.search(r'network_mode\s*=\s*"host"', JOBSPEC.read_text())


def test_otel_copies_dimensions_onto_child_spans() -> None:
    """Loop ticket `llm-spans-identity`: without it a session dimension stays on
    the root span, and the chat span, which carries the agent, gets none."""
    assert _otel()["config"]["apply_trace_dimensions_to_child_spans"] is True
