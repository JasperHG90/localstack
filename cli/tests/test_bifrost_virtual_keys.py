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


def test_openobserve_key_allows_every_ollama_model() -> None:
    """OpenObserve's judges may pick any Ollama model Bifrost serves."""
    block = _block(SERVICES_TF.read_text(), 'resource "bifrost_virtual_key" "openobserve" {')
    assert re.search(r'^\s*name\s*=\s*"openobserve"\s*$', block, flags=re.M)

    configs = re.findall(r"\{ provider = .*?\}(?=,?\n)", block)
    assert len(configs) == 1, configs
    config = configs[0]
    assert re.search(r'provider = "ollama"', config)
    models = re.search(r"allowed_models = \[([^\]]*)\]", config)
    assert models, config
    assert re.findall(r'"([^"]+)"', models.group(1)) == ["*"]
    assert re.search(r'key_ids = \["\*"\]', config)

    assert re.search(r"depends_on\s*=\s*\[null_resource\.bifrost_ready\]", block)


def _provider_configs(block: str) -> dict[str, str]:
    configs = {}
    for line in re.findall(r"\{ provider = .*?\}(?=,?\n)", block):
        provider = re.search(r'provider = "([^"]+)"', line)
        assert provider, line
        configs[provider.group(1)] = line
    return configs


def test_keys_allowing_embark_also_allow_local() -> None:
    """Every key open to all of embark is open to all of the local LLM server.

    Bifrost returns provider_configs in byte order, so `local` sits between
    `gemini` and `ollama` (spike:bifrost-local-provider/4).
    """
    text = SERVICES_TF.read_text()
    wildcard = 'allowed_models = ["*"]'
    matched = 0
    for name in re.findall(r'resource "bifrost_virtual_key" "([a-z_]+)"', text):
        block = _block(text, f'resource "bifrost_virtual_key" "{name}" {{')
        configs = _provider_configs(block)
        if wildcard not in configs.get("embark", ""):
            continue
        matched += 1
        assert wildcard in configs.get("local", ""), name
        assert 'key_ids = ["*"]' in configs["local"], name
        assert list(configs) == sorted(configs), name
    assert matched >= 2
