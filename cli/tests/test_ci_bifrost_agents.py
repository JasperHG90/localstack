"""Each AI agent in a GitHub workflow reads only its own Bifrost key from Vault.

The infrastructure root marks a `vault_ci_callers` entry `bifrost_agent`; its
jwt-github role then gets a policy reading one KV path. The applications root
creates the virtual key and writes it to that path. The two roots are applied
separately, so this test is what keeps their caller lists the same.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"
MOUNT = "secret"


def _block(text: str, header: str) -> str:
    start = text.find(header)
    if start == -1:
        pytest.fail(f"no `{header}` block")
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0 and text[i] == "}":
            return text[start : i + 1]
    pytest.fail(f"`{header}` block never closes")


def _default(path: Path, name: str, tmp_path: Path) -> Any:
    """A variable's default, as Terraform reads it."""
    terraform = shutil.which("terraform")
    if terraform is None:
        pytest.fail("terraform is not on PATH; this test renders the variables with it")
    (tmp_path / "main.tf").write_text(_block(path.read_text(), f'variable "{name}" {{'))
    printed = subprocess.run(
        [terraform, "console"],
        input=f"jsonencode(var.{name})\n",
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(json.loads(printed))


@pytest.fixture
def callers(tmp_path: Path) -> dict[str, Any]:
    value: dict[str, Any] = _default(INFRA / "variables.tf", "vault_ci_callers", tmp_path / "infra")
    return value


@pytest.fixture
def agents(tmp_path: Path) -> dict[str, Any]:
    value: dict[str, Any] = _default(APPS / "variables.tf", "ci_bifrost_agents", tmp_path / "apps")
    return value


@pytest.fixture(autouse=True)
def _dirs(tmp_path: Path) -> None:
    (tmp_path / "infra").mkdir()
    (tmp_path / "apps").mkdir()


def test_vault_policy_reads_only_the_callers_own_key() -> None:
    block = _block(
        (INFRA / "machine_roles.tf").read_text(), 'resource "vault_policy" "ci_bifrost" {'
    )
    assert re.search(
        r"for_each\s*=\s*\{\s*for name, caller in var\.vault_ci_callers\s*:"
        r"\s*name => caller if caller\.bifrost_agent\s*\}",
        block,
    ), "the policy is not one per bifrost_agent caller"
    assert re.search(r'name\s*=\s*"ci-bifrost-\$\{each\.key\}"', block)
    paths = re.findall(r'path "([^"]+)"', block)
    assert paths == ["${var.secret_mount}/data/default/ci/${each.key}/bifrost"], paths
    assert re.findall(r"capabilities\s*=\s*(\[[^\]]*\])", block) == ['["read"]']


def test_vault_role_carries_the_policy_only_for_bifrost_agents() -> None:
    role = _block(
        (INFRA / "machine_roles.tf").read_text(),
        'resource "vault_jwt_auth_backend_role" "github_ci" {',
    )
    assert re.search(
        r"each\.value\.bifrost_agent \? \[vault_policy\.ci_bifrost\[each\.key\]\.name\] : \[\]",
        role,
    ), "the role does not add ci-bifrost-<key> exactly when bifrost_agent is set"


def test_vault_caller_localstack_claude(callers: dict[str, Any]) -> None:
    assert callers["localstack-claude"] == {
        "repository": "JasperHG90/localstack",
        "ref": None,
        "any_ref": True,
        "environment": "lab",
        "workflow": "claude-ollama.yaml",
        "ov_sync": False,
        "bifrost_agent": True,
    }


def test_applications_agents_match_infra_callers(
    callers: dict[str, Any], agents: dict[str, Any]
) -> None:
    flagged = {name for name, caller in callers.items() if caller["bifrost_agent"]}
    assert flagged, "no bifrost_agent caller"
    assert set(agents) == flagged


def test_applications_agent_models_are_named_and_sorted(agents: dict[str, Any]) -> None:
    assert agents["localstack-claude"] == {"ollama_models": ["deepseek-v4.1-flash"]}
    for name, agent in agents.items():
        models = agent["ollama_models"]
        assert models, name
        assert "*" not in models, name
        assert models == sorted(models), f"{name}: Bifrost returns models sorted"


def test_applications_key_is_named_after_its_caller() -> None:
    block = _block(
        (APPS / "services.tf").read_text(), 'resource "bifrost_virtual_key" "ci_agent" {'
    )
    assert re.search(r"for_each\s*=\s*var\.ci_bifrost_agents\s*$", block, re.M)
    assert re.search(r"^\s*name\s*=\s*each\.key\s*$", block, re.M)
    configs = re.findall(r"\{ provider = .*?\}(?=,?\n)", block)
    assert configs == [
        '{ provider = "ollama", allowed_models = each.value.ollama_models, '
        'key_ids = ["*"], weight = 1 }'
    ]
    assert re.search(r"depends_on\s*=\s*\[null_resource\.bifrost_ready\]", block)


def test_applications_kv_path_matches_the_policy() -> None:
    block = _block(
        (APPS / "secrets.tf").read_text(), 'resource "vault_kv_secret_v2" "ci_bifrost_key" {'
    )
    assert re.search(r"for_each\s*=\s*bifrost_virtual_key\.ci_agent\s*$", block, re.M)
    assert re.search(r"mount\s*=\s*var\.secret_mount", block)
    assert re.search(r'name\s*=\s*"default/ci/\$\{each\.key\}/bifrost"', block)
    assert re.search(r"API_KEY\s*=\s*each\.value\.value", block)
