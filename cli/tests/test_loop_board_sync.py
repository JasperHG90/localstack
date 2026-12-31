"""Tests for the workflow that calls JasperHG90/loop-board, which tests the sync itself."""

import re
from pathlib import Path
from typing import Any

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "loop-board-sync.yaml"
CALLED = re.compile(r"JasperHG90/loop-board/\.github/workflows/sync\.yaml@[0-9a-f]{40}")


def _workflow() -> tuple[dict[Any, Any], dict[str, Any]]:
    workflow: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text())
    (job,) = workflow["jobs"].values()
    return workflow, job


def _group(owner: dict[Any, Any]) -> str | None:
    concurrency = owner.get("concurrency")
    return concurrency["group"] if isinstance(concurrency, dict) else concurrency


def test_caller_runs_the_pinned_reusable_workflow() -> None:
    workflow, job = _workflow()
    assert CALLED.fullmatch(job.get("uses", ""))
    assert "steps" not in job
    assert job.get("with", {}).get("project", "localstack loop") == "localstack loop"
    # GitHub cancels a run whose caller and called workflow share a group.
    assert "loop-board-called-sync" not in {_group(workflow), _group(job)}


def test_caller_runs_hourly_and_by_hand_only() -> None:
    workflow, _ = _workflow()
    # PyYAML reads the bare key `on` as the boolean True.
    triggers = workflow[True]
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    (entry,) = triggers["schedule"]
    minute, *rest = entry["cron"].split()
    assert 0 <= int(minute) < 60
    assert rest == ["*"] * 4


def test_caller_grants_two_permissions_and_one_secret() -> None:
    workflow, job = _workflow()
    permissions = job.get("permissions", workflow.get("permissions"))
    assert permissions == {"contents": "read", "issues": "write"}
    assert job.get("secrets") == {"LOOP_BOARD_TOKEN": "${{ secrets.LOOP_BOARD_TOKEN }}"}
