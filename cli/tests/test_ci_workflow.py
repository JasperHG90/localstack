"""The ci lint job puts every tool prek's system hooks call on the runner.

`nomad-fmt`, `terraform-fmt` and `terraform-validate` in .pre-commit-config.yaml
run binaries from PATH, and `terraform validate` reads the gitignored
`.ssh/id_rsa`. GitHub's runner has none of these, so each must come from a step
that runs before prek.

The Claude Code workflow calls agentgateway with a token from Vault, so its runs
show in OpenObserve as agent localstack-claude.
"""

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
CI = REPO_ROOT / ".github" / "workflows" / "ci.yaml"
CLAUDE = REPO_ROOT / ".github" / "workflows" / "claude-ollama.yaml"

TERRAFORM_VERSION = "1.16.5"
NOMAD_VERSION = "2.0.4"


def _lint_steps() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = yaml.safe_load(CI.read_text())["jobs"]["lint"]["steps"]
    return steps


def _index(steps: list[dict[str, Any]], match: str) -> int:
    hits = [i for i, s in enumerate(steps) if match in s.get("uses", "") + s.get("run", "")]
    assert hits, f"no lint step mentions {match!r}"
    return hits[0]


def test_lint_job_installs_hook_tools_before_prek() -> None:
    steps = _lint_steps()
    prek = _index(steps, "prek")

    terraform = _index(steps, "hashicorp/setup-terraform")
    assert steps[terraform]["with"]["terraform_version"] == TERRAFORM_VERSION

    nomad = _index(steps, "releases.hashicorp.com/nomad")
    nomad_step = steps[nomad]
    script = nomad_step["run"].replace(
        "${NOMAD_VERSION}", nomad_step.get("env", {}).get("NOMAD_VERSION", "")
    )
    assert f"nomad_{NOMAD_VERSION}_linux_amd64.zip" in script
    assert f"nomad_{NOMAD_VERSION}_SHA256SUMS" in script
    assert "sha256sum -c" in script

    key = _index(steps, ".ssh/id_rsa")

    assert max(terraform, nomad, key) < prek


def test_prek_step_sets_nomad_addr() -> None:
    """Both roots' nomad providers take their address from NOMAD_ADDR, and
    terraform validate requires it even though it never connects."""
    steps = _lint_steps()
    prek = steps[_index(steps, "prek")]
    assert prek.get("env", {}).get("NOMAD_ADDR")


def _claude() -> tuple[dict[Any, Any], dict[str, Any]]:
    workflow: dict[Any, Any] = yaml.safe_load(CLAUDE.read_text())
    return workflow, workflow["jobs"]["run"]


def _on(workflow: dict[Any, Any]) -> dict[str, Any]:
    # PyYAML reads the bare key `on` as the boolean True.
    on: dict[str, Any] = workflow[True]
    return on


def test_claude_workflow_has_no_pull_request_trigger() -> None:
    workflow, _ = _claude()
    triggers = set(_on(workflow))
    assert triggers == {"workflow_dispatch", "issues", "issue_comment"}


def test_claude_workflow_reaches_agentgateway_through_lab_auth() -> None:
    workflow, job = _claude()
    assert job["environment"] == "lab"
    assert job["timeout-minutes"]
    assert workflow["permissions"]["id-token"] == "write"
    assert job["env"]["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] == "1"
    uses = [step.get("uses", "") for step in job["steps"]]
    lab_auth = uses.index("./.github/actions/lab-auth")
    agent = uses.index("./.github/actions/agentgateway-agent")
    claude = next(i for i, u in enumerate(uses) if u.startswith("anthropics/claude-code-action@"))
    assert lab_auth < agent < claude
    assert job["steps"][lab_auth]["with"] == {"vault-role": "localstack-claude"}
    assert job["steps"][agent]["with"] == {
        "model": "${{ inputs.model || 'ollama/deepseek-v4.1-flash' }}"
    }
    with_ = job["steps"][claude]["with"]
    assert "anthropic_api_key" not in with_
    assert with_["classify_inline_comments"] is False
    assert "--model ${{ inputs.model || 'ollama/deepseek-v4.1-flash' }}" in with_["claude_args"]


def test_claude_workflow_names_ollama_models_and_no_old_secret() -> None:
    workflow, _ = _claude()
    model = _on(workflow)["workflow_dispatch"]["inputs"]["model"]
    assert model["default"] == "ollama/deepseek-v4.1-flash"
    text = CLAUDE.read_text()
    assert "OLLAMA_API_KEY" not in text
    assert "ollama.com" not in text
    assert "secrets." not in text


@pytest.mark.parametrize("event", ["workflow_dispatch", "issues", "issue_comment"])
def test_claude_prompt_step_writes_a_closed_output(tmp_path: Path, event: str) -> None:
    """The heredoc delimiter must start its own line, or the runner rejects the output."""
    _, job = _claude()
    step = next(s for s in job["steps"] if s.get("id") == "build_prompt")
    output = tmp_path / "output"
    output.write_text("")
    env = {
        "PATH": os.environ["PATH"],
        "GITHUB_OUTPUT": str(output),
        "EVENT": event,
        "DISPATCH_PROMPT": "Say hi.",
        "ISSUE_NUM": "1",
        "ISSUE_TITLE": "t",
        "ISSUE_BODY": "b",
    }
    subprocess.run(["bash", "-e", "-c", step["run"]], env=env, check=True)
    lines = output.read_text().split("\n")
    assert lines[0] == "value<<__EOF__"
    assert "__EOF__" in lines[1:], lines
