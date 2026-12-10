"""OpenViking sends a database client span for each Postgres statement.

OpenObserve's Infra > Databases page builds rows only from CLIENT spans that
carry db.system. OpenViking's own ov_postgres spans are INTERNAL, so the
derived image adds the psycopg instrumentation and the jobspec turns it on with
PYTHONPATH (spike:openobserve-databases-view/1). Eval rows r1 and r2 of loop
ticket `openobserve-databases-view`.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = REPO_ROOT / "applications" / "openviking" / "Dockerfile.openviking"
APPS = REPO_ROOT / "deployments" / "applications"
JOBSPEC = APPS / "services" / "openviking.hcl"
AUTO_INSTRUMENTATION = (
    "/app/.venv/lib/python3.13/site-packages/opentelemetry/instrumentation/auto_instrumentation"
)


def _run_steps() -> list[str]:
    """Each RUN instruction, continuation lines joined, comments dropped."""
    lines = [
        line for line in DOCKERFILE.read_text().splitlines() if not line.lstrip().startswith("#")
    ]
    joined = re.sub(r"\\\n", " ", "\n".join(lines))
    return [" ".join(i.split()) for i in joined.splitlines() if i.strip().startswith("RUN ")]


def _instrumentation_step() -> str:
    steps = [s for s in _run_steps() if "opentelemetry-instrumentation-psycopg" in s]
    assert len(steps) == 1, "one RUN step should install the psycopg instrumentation"
    return steps[0]


def test_dockerfile_installs_psycopg_and_dbapi_instrumentation_at_0_61b0() -> None:
    step = _instrumentation_step()
    packages = re.findall(r"opentelemetry-instrumentation-[\w-]+(?:==\S+)?", step)
    assert sorted(packages) == [
        "opentelemetry-instrumentation-dbapi==0.61b0",
        "opentelemetry-instrumentation-psycopg==0.61b0",
    ]


def test_dockerfile_installs_into_the_venv_with_no_deps_and_no_target() -> None:
    step = _instrumentation_step()
    assert step.startswith(
        "RUN /usr/local/bin/python3.13 -m pip --python /app/.venv/bin/python install "
    )
    assert "--no-deps" in step.split()
    assert "--target" not in step, "--target skips or deletes the opentelemetry namespace package"


def _job_env() -> dict[str, str]:
    block = re.search(r"^\s*env\s*\{(.*?)^\s*\}", JOBSPEC.read_text(), re.M | re.S)
    assert block, "the openviking task should have an env block"
    return dict(re.findall(r'^\s*([A-Z_][A-Z0-9_]*)\s*=\s*"([^"]*)"', block.group(1), re.M))


def test_openviking_image_names_the_instrumented_tag() -> None:
    pins = re.findall(
        r'^\s*openviking_image\s*=\s*"([^"]+)"', (APPS / "services.tf").read_text(), re.M
    )
    assert pins == ["ghcr.io/jasperhg90/openviking:v0.5.6-3"]


def test_task_sets_pythonpath_to_the_auto_instrumentation_folder() -> None:
    assert _job_env().get("PYTHONPATH") == AUTO_INSTRUMENTATION
