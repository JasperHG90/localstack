"""The derived OpenViking image keeps model results it already paid for.

OpenViking 0.5.6 takes two sidecar locks in openviking/storage/abstract_overview.py
with a 0 s wait. The first comes after the overview model call, so a busy lock
throws that paid result away or requeues the whole job to pay again
(spike:openviking-semantic-loop/2). The image patches both calls to wait.
Eval row r1 of loop ticket `openviking-semantic-loop`.
"""

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
IMAGE_DIR = REPO_ROOT / "applications" / "openviking"
PATCH = IMAGE_DIR / "keep-paid-results.patch"
DOCKERFILE = IMAGE_DIR / "Dockerfile.openviking"
CONFIG = REPO_ROOT / "deployments" / "applications" / "services" / "openviking" / "ov.conf.json"
SERVICES = REPO_ROOT / "deployments" / "applications" / "services.tf"
SITE_PACKAGES = "/app/.venv/lib/python3.13/site-packages"


def test_patch_gives_both_sidecar_locks_a_wait() -> None:
    patch = PATCH.read_text()
    assert "+++ b/openviking/storage/abstract_overview.py" in patch
    removed = [line for line in patch.splitlines() if line.startswith("-") and "pathlock" in line]
    added = re.findall(r"^\+.*timeout_secs=\w+", patch, re.M)
    assert len(removed) == 2, "the patch should replace both timeout-0 lock calls"
    assert len(added) == 2, "each replaced lock call should pass timeout_secs"


def _instructions(dockerfile: str) -> list[str]:
    """Each Dockerfile instruction, continuation lines joined, comments dropped."""
    lines = [line for line in dockerfile.splitlines() if not line.lstrip().startswith("#")]
    return [i.strip() for i in re.sub(r"\\\n", " ", "\n".join(lines)).splitlines() if i.strip()]


def test_dockerfile_applies_the_patch_and_fails_when_it_does_not_fit() -> None:
    instructions = _instructions(DOCKERFILE.read_text())
    assert "COPY keep-paid-results.patch /tmp/keep-paid-results.patch" in instructions
    runs = [i for i in instructions if i.startswith("RUN ") and "patch -p1 --dry-run" in i]
    assert len(runs) == 1, "no single RUN dry-runs the patch, so a moved base would apply silently"
    steps = [step.strip() for step in runs[0].removeprefix("RUN ").split("&&")]
    assert f"cd {SITE_PACKAGES}" in steps, "the patch is not applied in the venv's site-packages"
    dry = steps.index("patch -p1 --dry-run < /tmp/keep-paid-results.patch")
    real = steps.index("patch -p1 < /tmp/keep-paid-results.patch")
    assert steps.index(f"cd {SITE_PACKAGES}") < dry < real
    assert not any(";" in step or "||" in step for step in steps), (
        "every step must be joined with && so a failed apply fails the build"
    )


def test_vlm_retries_once() -> None:
    text = re.sub(r"\{\{[^}]*\}\}", "x", CONFIG.read_text())
    text = re.sub(r"\$\{[^}]*\}", "", text)
    assert json.loads(text)["vlm"]["max_retries"] == 1


def test_image_tag_moves_to_the_patched_build() -> None:
    pins = re.findall(r'^\s*openviking_image\s*=\s*"([^"]+)"', SERVICES.read_text(), re.M)
    assert pins == ["ghcr.io/jasperhg90/openviking:v0.5.6-2"]
