"""The kmctl-ci virtual key allows only the three Ollama models kmctl's CI uses.

kmctl's knowledge audit holds this key in a GitHub secret, so a leaked copy
should reach as little as possible: one provider, three named models, no
wildcard. The models are listed alphabetically, as Bifrost returns them, so
the provider's post-apply consistency check sees the order it wrote.
"""

import re
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
SERVICES_TF = Path(__file__).resolve().parents[2] / "deployments" / "applications" / "services.tf"

KMCTL_CI_MODELS = ["deepseek-v4.1-flash", "gemma4:31b", "inkling-2-small"]


def _block(text: str, header: str) -> str:
    start = text.find(header)
    if start == -1:
        pytest.fail(f"no `{header}` block")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    pytest.fail(f"`{header}` block never closes")


def test_kmctl_ci_key() -> None:
    block = _block(SERVICES_TF.read_text(), 'resource "bifrost_virtual_key" "kmctl_ci" {')
    assert re.search(r'^\s*name\s*=\s*"kmctl-ci"\s*$', block, flags=re.M)

    configs = re.findall(r"\{ provider = .*?\}(?=,?\n)", block)
    assert len(configs) == 1, configs
    config = configs[0]
    assert re.search(r'provider = "ollama"', config)
    models = re.search(r"allowed_models = \[([^\]]*)\]", config)
    assert models, config
    assert re.findall(r'"([^"]+)"', models.group(1)) == KMCTL_CI_MODELS
    assert re.search(r'key_ids = \["\*"\]', config)

    assert re.search(r"depends_on\s*=\s*\[null_resource\.bifrost_ready\]", block)


def test_openobserve_key_reaches_only_deepseek_v4_1_flash() -> None:
    """OpenObserve's AI agent uses one model, so its key names only that one."""
    block = _block(SERVICES_TF.read_text(), 'resource "bifrost_virtual_key" "openobserve" {')
    assert re.search(r'^\s*name\s*=\s*"openobserve"\s*$', block, flags=re.M)

    configs = re.findall(r"\{ provider = .*?\}(?=,?\n)", block)
    assert len(configs) == 1, configs
    config = configs[0]
    assert re.search(r'provider = "ollama"', config)
    models = re.search(r"allowed_models = \[([^\]]*)\]", config)
    assert models, config
    assert re.findall(r'"([^"]+)"', models.group(1)) == ["deepseek-v4.1-flash"]
    assert re.search(r'key_ids = \["\*"\]', config)

    assert re.search(r"depends_on\s*=\s*\[null_resource\.bifrost_ready\]", block)
