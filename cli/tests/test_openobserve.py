"""Drift tests: OpenObserve runs keyless on SeaweedFS and keeps its root
password in Vault.

Each test pins one way the job could quietly go wrong, from eval rows r1 and
r3 of loop ticket `mlflow-to-openobserve`. OpenObserve falls back to web
identity only when `ZO_S3_ACCESS_KEY` and `ZO_S3_SECRET_KEY` are empty
(`src/infra/src/storage/remote.rs` at v1.2.0), and object_store refuses a
plain-http STS call (spike:mlflow-to-openobserve/3).
"""

import re
from pathlib import Path
from typing import Any

import pytest

from tests.fixtures.seaweedfs_iam import render_iam

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENTS = REPO_ROOT / "deployments"
APPS = DEPLOYMENTS / "applications"
INFRA = DEPLOYMENTS / "infrastructure"
JOBSPEC = APPS / "services" / "openobserve.hcl"

JOB = "openobserve"
NODE = "orangepi4a"
STATIC_KEYS = ("ZO_S3_ACCESS_KEY", "ZO_S3_SECRET_KEY", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")


def _block(text: str, header: str) -> str:
    """The body of the first block whose opening line matches `header`, by brace depth."""
    match = re.search(header, text, re.M)
    if not match:
        pytest.fail(f"no block matching {header!r}")
    start = text.index("{", match.start())
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start + 1 : i]
    pytest.fail(f"block {header!r} never closes")


@pytest.fixture(scope="module")
def jobspec() -> str:
    if not JOBSPEC.exists():
        pytest.fail(f"{JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def env(jobspec: str) -> dict[str, str]:
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', _block(jobspec, r"^\s*env\s*\{"), re.M))


def _template_lines(jobspec: str) -> dict[str, str]:
    """Every `NAME=value` line in the jobspec's template heredocs."""
    found: dict[str, str] = {}
    for data in re.findall(r"data\s*=\s*<<-?(\w+)\n(.*?)\n\s*\1\s*$", jobspec, re.S | re.M):
        found.update(re.findall(r"^\s*([A-Z_][A-Z0-9_]*)=(.*)$", data[1], re.M))
    return found


def _job_call() -> str:
    return _block((APPS / "services.tf").read_text(), r'^resource "nomad_job" "openobserve"')


def test_image_is_pinned_to_v1_2_0(jobspec: str) -> None:
    images = re.findall(r'^\s*image\s*=\s*"([^"]+)"', jobspec, re.M)
    assert images == ["docker.io/openobserve/openobserve:v1.2.0"]


def test_job_runs_on_orangepi4a(jobspec: str) -> None:
    assert re.search(rf'^job "{JOB}"', jobspec, re.M)
    constraint = _block(jobspec, r"^\s*constraint\s*\{")
    assert 'attribute = "$${attr.unique.hostname}"' in constraint
    assert re.search(rf'value\s*=\s*"{NODE}"', constraint)


def test_local_mode_stores_data_in_its_own_bucket(env: dict[str, str]) -> None:
    assert env["ZO_LOCAL_MODE"] == "true"
    assert env["ZO_LOCAL_MODE_STORAGE"] == "s3"
    assert env["ZO_S3_BUCKET_NAME"] == JOB
    assert env["ZO_S3_FEATURE_FORCE_HOSTED_STYLE"] == "false", "SeaweedFS serves path-style"


def test_retention_is_set_below_the_ten_year_default(env: dict[str, str]) -> None:
    days = env.get("ZO_COMPACT_DATA_RETENTION_DAYS")
    assert days, "unset, OpenObserve keeps data for 3650 days"
    # OpenObserve refuses to start with a retention under 3 days.
    assert 3 <= int(days) < 3650


@pytest.mark.parametrize("key", STATIC_KEYS)
def test_no_static_s3_key_anywhere_in_the_job(jobspec: str, key: str) -> None:
    """Set to anything, even empty, it is one edit from a static key."""
    assert key not in jobspec
    assert key not in _job_call()


def test_credentials_come_from_the_workload_identity(jobspec: str, env: dict[str, str]) -> None:
    identity = _block(jobspec, r"^\s*identity\s*\{")
    assert re.search(r'aud\s*=\s*\["seaweedfs"\]', identity)
    assert re.search(r"file\s*=\s*true", identity)
    filepath = re.search(r'filepath\s*=\s*"([^"]+)"', identity)
    assert filepath
    assert env["AWS_WEB_IDENTITY_TOKEN_FILE"] == "/" + filepath.group(1)
    assert env["AWS_ROLE_ARN"] == f"arn:aws:iam::role/{JOB}"
    assert env["AWS_ROLE_SESSION_NAME"]


def test_sts_endpoint_is_https(env: dict[str, str]) -> None:
    """object_store forces HTTPS for STS and fails on a plain-http endpoint."""
    assert env["AWS_ENDPOINT_URL_STS"].startswith("https://")


def test_s3_data_goes_straight_to_seaweedfs(env: dict[str, str]) -> None:
    """Only STS needs the edge route; data through HAProxy would load firebat."""
    assert env["ZO_S3_SERVER_URL"] == "http://${s3_host}:8333"


def test_data_dir_is_the_host_volume_on_the_same_node(jobspec: str, env: dict[str, str]) -> None:
    group_volume = _block(jobspec, r'^\s*volume\s+"\w+"\s*\{')
    source = re.search(r'source\s*=\s*"([^"]+)"', group_volume)
    assert source, "the group's volume names no source"
    mount = _block(jobspec, r"^\s*volume_mount\s*\{")
    destination = re.search(r'destination\s*=\s*"([^"]+)"', mount)
    assert destination
    assert env["ZO_DATA_DIR"].rstrip("/") == destination.group(1).rstrip("/")

    volume = _block(
        (INFRA / "services.tf").read_text(),
        rf'^resource "nomad_dynamic_host_volume" "{source.group(1)}"',
    )
    assert re.search(rf'name\s*=\s*"{source.group(1)}"', volume)
    assert re.search(rf'value\s*=\s*"{NODE}"', volume), "the volume is on another node"


@pytest.fixture(scope="module")
def iam(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    return render_iam(tmp_path_factory.mktemp("iam"))


def test_role_trusts_only_its_own_job(iam: dict[str, Any]) -> None:
    [role] = [r for r in iam["roles"] if r["roleName"] == JOB]
    [statement] = role["trustPolicy"]["Statement"]
    assert statement["Principal"] == {"Federated": "nomad"}
    assert statement["Condition"] == {
        "StringEquals": {"oidc:nomad_job_id": JOB},
        "StringLike": {"oidc:sub": f"global:default:{JOB}:*"},
    }
    assert role["attachedPolicies"] == [JOB]


def test_role_reaches_only_its_own_bucket(iam: dict[str, Any]) -> None:
    [policy] = [p for p in iam["policies"] if p["name"] == JOB]
    [statement] = policy["document"]["Statement"]
    assert statement["Resource"] == [f"arn:aws:s3:::{JOB}", f"arn:aws:s3:::{JOB}/*"]


def test_bucket_has_no_static_key_user() -> None:
    storage = (APPS / "storage.tf").read_text()
    bucket = _block(storage, rf"^\s*{JOB}\s*=\s*\{{")
    assert re.search(r"writers\s*=\s*\[\]", bucket)
    assert re.search(r"readers\s*=\s*\[\]", bucket)


def test_root_password_is_a_random_password_with_every_character_class() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    password = _block(secrets, r'^resource "random_password" "openobserve_root"')
    for setting in ("min_upper", "min_lower", "min_numeric", "min_special"):
        value = re.search(rf"{setting}\s*=\s*(\d+)", password)
        assert value and int(value.group(1)) >= 1, f"{setting} is not at least 1"
    special = re.search(r'override_special\s*=\s*"([^"]*)"', password)
    assert special, "the special set must be pinned to characters an env file keeps"
    assert not set(special.group(1)) & set("\"'`$\\# ")


def test_root_password_is_written_to_vault_kv() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    kv = _block(secrets, r'^resource "vault_kv_secret_v2" "openobserve_root"')
    assert re.search(r'name\s*=\s*"default/openobserve/root"', kv)
    assert "password = random_password.openobserve_root.result" in kv
    assert "root_secret = vault_kv_secret_v2.openobserve_root.path" in _job_call()


def test_root_password_is_rendered_from_vault_never_a_literal(jobspec: str) -> None:
    lines = _template_lines(jobspec)
    secret = '{{ with secret "${root_secret}" }}'
    assert lines["ZO_ROOT_USER_PASSWORD"] == f'"{secret}{{{{ .Data.data.password }}}}{{{{ end }}}}"'
    assert lines["ZO_ROOT_USER_EMAIL"] == f'"{secret}{{{{ .Data.data.email }}}}{{{{ end }}}}"'
    assert "vault {}" in jobspec


def test_root_password_appears_nowhere_else_in_deployments(jobspec: str) -> None:
    """Only the one template line names it: no env, no .tf, no other jobspec."""
    hits = [
        path.relative_to(REPO_ROOT)
        for path in DEPLOYMENTS.rglob("*")
        if path.suffix in (".tf", ".hcl") and "ZO_ROOT_USER_PASSWORD" in path.read_text()
    ]
    assert hits == [JOBSPEC.relative_to(REPO_ROOT)]
    assert jobspec.count("ZO_ROOT_USER_PASSWORD") == 1
