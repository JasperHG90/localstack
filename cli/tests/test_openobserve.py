"""Drift tests: OpenObserve runs keyless on SeaweedFS and keeps its root
password in Vault.

Each test pins one way the job could quietly go wrong, from eval rows r1 and
r3 of loop ticket `mlflow-to-openobserve`. OpenObserve falls back to web
identity only when `ZO_S3_ACCESS_KEY` and `ZO_S3_SECRET_KEY` are empty
(`src/infra/src/storage/remote.rs` at v1.2.0), and object_store refuses a
plain-http STS call (spike:mlflow-to-openobserve/3).
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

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


ENTERPRISE_IMAGE = (
    "public.ecr.aws/zinclabs/openobserve-enterprise"
    "@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
)


def test_image_is_the_enterprise_build_pinned_by_index_digest(jobspec: str) -> None:
    """ECR, because o2cr.ai refuses anonymous pulls (spike:openobserve-enterprise/1)."""
    images = re.findall(r'^\s*image\s*=\s*"([^"]+)"', jobspec, re.M)
    assert images == [ENTERPRISE_IMAGE]


def test_telemetry_is_on_as_the_enterprise_eula_requires(env: dict[str, str]) -> None:
    assert env.get("ZO_TELEMETRY") == "true"


def test_openfga_is_enabled_and_reached_on_loopback(env: dict[str, str]) -> None:
    """With no OpenFGA running, OpenObserve panics at start (spike:openobserve-enterprise/2)."""
    assert env.get("O2_OPENFGA_ENABLED") == "true"
    assert re.fullmatch(r"http://127\.0\.0\.1:\d+", env.get("O2_OPENFGA_BASE_URL", ""))


def test_service_streams_are_off_so_log_detail_shows_view_trace(env: dict[str, str]) -> None:
    """spike:openobserve-log-trace-links/2: the button shows only with service streams off."""
    assert env.get("O2_SERVICE_STREAMS_ENABLED") == "false"


def test_log_level_is_warn_so_its_own_info_lines_stay_out_of_the_log_streams(
    env: dict[str, str],
) -> None:
    """At info it wrote about 84,000 lines an hour, 80% of the nomad stream, on 2026-12-10.

    The binary reads RUST_LOG; ZO_LOG_LEVEL was applied and changed nothing.
    """
    assert env.get("RUST_LOG") == "warn"
    assert "ZO_LOG_LEVEL" not in env


def test_memory_is_1536_mb(jobspec: str) -> None:
    """At 1024 MB a 24-hour log search OOM-killed OpenObserve (ticket openobserve-logs)."""
    resources = _block(_block(jobspec, rf'^\s*task "{JOB}"'), r"^\s*resources\s*\{")
    assert re.findall(r"^\s*memory\s*=\s*(\d+)\s*$", resources, re.M) == ["1536"]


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


# ---- Alloy's ingestion token and firewall: loop ticket `openobserve-alloy-traces` ----

MINT_SCRIPT = REPO_ROOT / "scripts" / "openobserve_mint_ingest_token.sh"
TOKEN_KV = "default/alloy/openobserve"
ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"
NODES = ("192.168.2.30", "192.168.2.29", "192.168.2.46", "192.168.2.47", "192.168.2.50")

# Stand-ins for the commands the mint script runs. Each logs its argv, one JSON
# list per line, so a test can check that no secret reached a command line.
# The curl stand-in answers like OpenObserve: 401 unless the root login came in
# on stdin, and a token list held in a JSON file.
_STUB = r"""#!__PYTHON__
import json, os, sys
from pathlib import Path

state = Path(os.environ["STUB_STATE"])
name = Path(sys.argv[0]).name
with (state / "argv.jsonl").open("a") as log:
    log.write(json.dumps([name, *sys.argv[1:]]) + "\n")
args = sys.argv[1:]

if name == "vault":
    if args[:2] == ["kv", "get"]:
        fields = {
            "-field=email": os.environ["STUB_EMAIL"],
            "-field=password": os.environ["STUB_PASSWORD"],
        }
        print(next(v for k, v in fields.items() if k in args))
    elif args[:2] == ["kv", "patch"]:
        (state / "patched").write_text(sys.stdin.read())
        (state / "patch_args").write_text(json.dumps(args))
        print("== Secret Path ==")
elif name == "curl":
    url = next(a for a in args if a.startswith("http"))
    if url.endswith("/healthz"):
        calls = state / "healthz_calls"
        n = int(calls.read_text()) + 1 if calls.exists() else 1
        calls.write_text(str(n))
        sys.exit(0 if n >= int(os.environ["STUB_HEALTHY_AFTER"]) else 7)
    config = sys.stdin.read() if "-K" in args else ""
    login = f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"'
    if login not in config:
        sys.exit(22)
    tokens = json.loads((state / "tokens.json").read_text())
    if "--data" in args:
        new = json.loads(args[args.index("--data") + 1])["name"]
        if any(t["name"] == new for t in tokens):
            sys.exit(22)
        tokens.append({"name": new, "token": os.environ["STUB_NEW_TOKEN"], "enabled": True})
        (state / "tokens.json").write_text(json.dumps(tokens))
        print(json.dumps({"data": tokens[-1]}))
    else:
        print(json.dumps({"data": tokens}))
"""


def _run_mint(
    tmp_path: Path, tokens: list[dict[str, Any]], *, healthy_after: int = 1, name: str = "alloy"
) -> tuple[subprocess.CompletedProcess[str], Path]:
    bin_dir = tmp_path / "bin"
    state = tmp_path / "state"
    bin_dir.mkdir()
    state.mkdir()
    (state / "tokens.json").write_text(json.dumps(tokens))
    stub = _STUB.replace("__PYTHON__", sys.executable)
    for command in ("vault", "ssh", "curl", "sleep"):
        (bin_dir / command).write_text(stub)
        (bin_dir / command).chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "STUB_STATE": str(state),
        "STUB_EMAIL": ROOT_EMAIL,
        "STUB_PASSWORD": ROOT_PASSWORD,
        "STUB_NEW_TOKEN": "o2oi_newlyMintedTokenValue0001",
        "STUB_HEALTHY_AFTER": str(healthy_after),
    }
    result = subprocess.run(
        [
            "bash",
            str(MINT_SCRIPT),
            "orangepi@192.168.2.29",
            str(tmp_path / "id_rsa"),
            "secret",
            "default/openobserve/root",
            TOKEN_KV,
            name,
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result, state


def _calls(state: Path, command: str) -> list[list[str]]:
    lines = (state / "argv.jsonl").read_text().splitlines()
    return [call[1:] for call in map(json.loads, lines) if call[0] == command]


def _posts(state: Path) -> list[list[str]]:
    return [call for call in _calls(state, "curl") if "--data" in call]


def _mint_resource() -> str:
    return _block(
        (APPS / "secrets.tf").read_text(), r'^resource "terraform_data" "openobserve_alloy_token"'
    )


def test_mint_runs_on_every_apply() -> None:
    """A wiped data volume deletes the token without changing the job."""
    assert re.search(r"^\s*triggers_replace\s*=\s*timestamp\(\)\s*$", _mint_resource(), re.M)


def test_mint_waits_for_the_new_openobserve_and_the_firewall() -> None:
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _mint_resource())
    assert depends
    assert {"nomad_job.openobserve", "null_resource.firewall"} <= {
        d.strip() for d in depends.group(1).split(",")
    }
    # Registration is not readiness: without this, /healthz can answer from
    # the old alloc while it stops.
    assert re.search(r"^\s*detach\s*=\s*false\s*$", _job_call(), re.M)


def test_mint_provisioner_runs_the_script_for_the_alloy_token() -> None:
    provisioner = _block(_mint_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_mint_ingest_token.sh" in provisioner
    assert f'"{TOKEN_KV}"' in provisioner
    assert '"alloy"' in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner


def test_token_kv_has_one_writer_and_no_output() -> None:
    """The infrastructure root owns the path. The mint only patches it."""
    infra = (INFRA / "secrets.tf").read_text()
    assert len(re.findall(rf'name\s*=\s*"{TOKEN_KV}"', infra)) == 1
    for tf in APPS.glob("*.tf"):
        text = tf.read_text()
        assert TOKEN_KV not in "".join(_block_bodies(text, r'^resource "vault_kv_secret_v2"')), (
            tf.name
        )
        assert not re.search(r'^output "', text, re.M), f"{tf.name} declares an output"


def _block_bodies(text: str, header: str) -> list[str]:
    return [_block(text[m.start() :], header) for m in re.finditer(header, text, re.M)]


def test_mint_creates_the_token_when_absent_and_patches_it_into_kv(tmp_path: Path) -> None:
    result, state = _run_mint(
        tmp_path, [{"name": "default", "token": "o2oi_orgDefault", "enabled": True}]
    )
    assert result.returncode == 0, result.stderr
    [post] = _posts(state)
    assert json.loads(post[post.index("--data") + 1]) == {"name": "alloy"}
    assert (state / "patched").read_text() == "o2oi_newlyMintedTokenValue0001"
    patch_args = json.loads((state / "patch_args").read_text())
    assert patch_args[-2:] == [TOKEN_KV, "token=-"]
    assert "-mount=secret" in patch_args
    assert any("-O" in call and "exit" in call for call in _calls(state, "ssh")), (
        "the tunnel is left open"
    )


def test_mint_reuses_an_existing_token_and_posts_nothing(tmp_path: Path) -> None:
    result, state = _run_mint(
        tmp_path, [{"name": "alloy", "token": "o2oi_alreadyThere", "enabled": True}]
    )
    assert result.returncode == 0, result.stderr
    assert _posts(state) == []
    assert (state / "patched").read_text() == "o2oi_alreadyThere"


def test_mint_takes_the_token_name_as_an_argument_for_rotation(tmp_path: Path) -> None:
    result, state = _run_mint(
        tmp_path, [{"name": "alloy", "token": "o2oi_old", "enabled": True}], name="alloy-2"
    )
    assert result.returncode == 0, result.stderr
    [post] = _posts(state)
    assert json.loads(post[post.index("--data") + 1]) == {"name": "alloy-2"}
    assert (state / "patched").read_text() == "o2oi_newlyMintedTokenValue0001"


def test_mint_keeps_token_and_root_password_off_command_lines_and_output(tmp_path: Path) -> None:
    result, state = _run_mint(tmp_path, [])
    assert result.returncode == 0, result.stderr
    argv = (state / "argv.jsonl").read_text()
    for secret in (ROOT_PASSWORD, "o2oi_newlyMintedTokenValue0001"):
        assert secret not in argv
        assert secret not in result.stdout
        assert secret not in result.stderr
    script = MINT_SCRIPT.read_text()
    assert not re.search(r"^\s*set\s+-\w*x", script, re.M)


def test_mint_token_health_wait_is_bounded(tmp_path: Path) -> None:
    result, state = _run_mint(tmp_path, [], healthy_after=10_000)
    assert result.returncode != 0
    assert int((state / "healthz_calls").read_text()) <= 120
    assert _posts(state) == []
    assert not (state / "patched").exists()


def test_mint_token_waits_until_healthz_answers(tmp_path: Path) -> None:
    result, state = _run_mint(tmp_path, [], healthy_after=5)
    assert result.returncode == 0, result.stderr
    assert int((state / "healthz_calls").read_text()) == 5


def test_mint_refuses_to_patch_a_value_that_is_not_a_token(tmp_path: Path) -> None:
    result, state = _run_mint(tmp_path, [{"name": "alloy", "token": "", "enabled": True}])
    assert result.returncode != 0
    assert not (state / "patched").exists()


def test_firewall_admits_5080_from_every_alloy_node() -> None:
    """Alloy is a system job: a node missing here silently drops its spans."""
    services = (APPS / "services.tf").read_text()
    firewall = _block(services, r"^\s*firewall_rules\s*=\s*\{")
    entry = _block(firewall, rf"^\s*{JOB}\s*=\s*\{{")
    assert re.search(r'host\s*=\s*"192\.168\.2\.29"', entry)
    rules = set(re.findall(r'"(allow [^"]+)"', entry))
    assert rules == {f"allow from {node} to any port 5080 proto tcp" for node in NODES}


# ---- Prometheus remote_write (eval row r1 of loop ticket openobserve-metrics-dashboards) ----

PROMETHEUS = INFRA / "services" / "prometheus.hcl"
PROMETHEUS_TOKEN_KV = "default/prometheus/openobserve"
REMOTE_WRITE_URL = "http://192.168.2.29:5080/api/default/prometheus/api/v1/write"
UBUNTU = "192.168.2.47"


def _prometheus_heredoc(marker: str) -> str:
    for match in re.finditer(
        r"data\s*=\s*<<-?(\w+)\n(.*?)\n\s*\1\s*$", PROMETHEUS.read_text(), re.S | re.M
    ):
        if marker in match.group(2):
            return match.group(2)
    pytest.fail(f"no heredoc in prometheus.hcl holds {marker!r}")


@pytest.fixture(scope="module")
def remote_write() -> dict[str, Any]:
    rendered = re.sub(r"\{\{.*?\}\}", "x", _prometheus_heredoc("remote_write:"))
    entries = yaml.safe_load(rendered).get("remote_write") or []
    assert len(entries) == 1, entries
    entry: dict[str, Any] = entries[0]
    return entry


def test_remote_write_goes_to_openobserves_prometheus_endpoint(
    remote_write: dict[str, Any],
) -> None:
    assert remote_write["url"] == REMOTE_WRITE_URL


def test_remote_write_sends_no_metadata(remote_write: dict[str, Any]) -> None:
    """Metadata bypasses write_relabel_configs, and OpenObserve makes an empty
    stream for every metric it describes: 2,026 of them on 2026-12-09."""
    assert remote_write.get("metadata_config", {}).get("send") is False


def test_remote_write_password_is_a_file_rendered_from_vault(remote_write: dict[str, Any]) -> None:
    auth = remote_write["basic_auth"]
    assert "password" not in auth, "the token is a literal in the config"
    path = auth["password_file"]
    assert path.startswith("/secrets/"), path
    templates = [
        _block(PROMETHEUS.read_text()[m.start() :], r"^\s*template\s*\{")
        for m in re.finditer(r"^\s*template\s*\{", PROMETHEUS.read_text(), re.M)
    ]
    rendering = [t for t in templates if f'"{path.lstrip("/")}"' in t]
    assert len(rendering) == 1, f"no template renders {path}"
    assert (
        '"{{ with secret \\"${openobserve_token_secret}\\" }}{{ .Data.data.token }}{{ end }}"'
        in rendering[0]
    )
    job = _block((INFRA / "services.tf").read_text(), r'^resource "nomad_job" "prometheus"')
    assert re.search(
        r"openobserve_token_secret\s*=\s*vault_kv_secret_v2\.prometheus_openobserve\.path", job
    )


def test_remote_write_placeholder_is_non_empty_and_never_read_back() -> None:
    kv = _block(
        (INFRA / "secrets.tf").read_text(),
        r'^resource "vault_kv_secret_v2" "prometheus_openobserve"',
    )
    assert re.search(rf'name\s*=\s*"{PROMETHEUS_TOKEN_KV}"', kv)
    token = re.search(r'token\s*=\s*"([^"]*)"', kv)
    assert token and token.group(1), "the placeholder is empty"
    assert re.search(r"^\s*disable_read\s*=\s*true\s*$", kv, re.M)
    assert re.search(r"ignore_changes\s*=\s*\[\s*data_json\s*\]", kv)


def test_remote_write_keeps_only_listed_names_in_prometheus_case(
    remote_write: dict[str, Any],
) -> None:
    """The keep rule runs before OpenObserve lowercases names, so a lowercased
    entry would match nothing."""
    rule = remote_write["write_relabel_configs"][0]
    assert rule["action"] == "keep"
    assert rule["source_labels"] == ["__name__", "job"]
    names = [n for group in re.findall(r"\(([^()]*)\);", rule["regex"]) for n in group.split("|")]
    assert all(re.fullmatch(r"[A-Za-z_:][A-Za-z0-9_:]*", n) for n in names), names
    assert "node_memory_MemTotal_bytes" in names
    assert any(n.startswith("SeaweedFS_") for n in names)


def _prometheus_mint_resource() -> str:
    return _block(
        (APPS / "secrets.tf").read_text(),
        r'^resource "terraform_data" "openobserve_prometheus_token"',
    )


def test_remote_write_token_is_minted_on_every_apply() -> None:
    mint = _prometheus_mint_resource()
    assert re.search(r"^\s*triggers_replace\s*=\s*timestamp\(\)\s*$", mint, re.M)
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", mint)
    assert depends
    assert {"nomad_job.openobserve", "null_resource.firewall"} <= {
        d.strip() for d in depends.group(1).split(",")
    }
    provisioner = _block(mint, r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_mint_ingest_token.sh" in provisioner
    assert f'"{PROMETHEUS_TOKEN_KV}"' in provisioner
    assert '"prometheus"' in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner


def test_remote_write_token_kv_has_one_writer() -> None:
    infra = (INFRA / "secrets.tf").read_text()
    assert len(re.findall(rf'name\s*=\s*"{PROMETHEUS_TOKEN_KV}"', infra)) == 1
    for tf in APPS.glob("*.tf"):
        bodies = "".join(_block_bodies(tf.read_text(), r'^resource "vault_kv_secret_v2"'))
        assert PROMETHEUS_TOKEN_KV not in bodies, tf.name


def test_remote_write_source_is_admitted_on_5080() -> None:
    """Prometheus runs on ubuntu, which the firewall admits as an Alloy node."""
    assert re.search(r'value\s*=\s*"ubuntu"', PROMETHEUS.read_text())
    assert UBUNTU in NODES


# ---- The o2-ai agent behind the AI assistant: loop ticket `openobserve-bifrost-llm` ----

AGENT_JOBSPEC = APPS / "services" / "openobserve-agent.hcl"
AGENT_IMAGE = (
    "ghcr.io/openobserve/o2-ai"
    "@sha256:7b88425132b35aaf495550233a13e183c96b5d9fb1d1466ca0fd0c2c77ea04a5"
)
AGENT_NODE = "jetson-orin-nano"
AGENT_PORT = "8004"
AGENT_URL = "http://192.168.2.46:8004"
AGENT_SECRET_NAMES = ("O2_AI_API_KEY", "O2_INTERNAL_API_SECRET", "O2_AI_INTERNAL_SECRET")
# Every setting the agent's env must hold (spike:openobserve-bifrost-llm/8).
AGENT_ENV = {
    "O2_AI_PORT": AGENT_PORT,
    "O2_TOOL_API_URL": "http://192.168.2.29:5080/api/default/mcp",
    "O2_AI_GATEWAY_ENABLED": "true",
    "O2_AI_GATEWAY_URL": "http://192.168.2.50:8080",
    "O2_AI_MODEL": "ollama/deepseek-v4.1-flash",
    "O2_REQUIRE_INTERNAL_SECRET": "true",
    "O2_TITLE_GENERATION_ENABLED": "false",
    "O2_OPENCODE_BASH_SANDBOX": "false",
    "O2_OPENCODE_GUARD_BANNER_TIMEOUT": "300",
    "O2_DOCS_URL": "",
    "LITELLM_LOCAL_MODEL_COST_MAP": "True",
    "OPENCODE_DISABLE_AUTOCOMPACT": "1",
    "OPENCODE_DISABLE_MODELS_FETCH": "1",
    "OPENCODE_DISABLE_LSP_DOWNLOAD": "1",
}


def _secrets_tf() -> str:
    return (APPS / "secrets.tf").read_text()


def _agent_job_call() -> str:
    return _block((APPS / "services.tf").read_text(), r'^resource "nomad_job" "openobserve_agent"')


def _templatefile_vars(call: str) -> dict[str, str]:
    return dict(re.findall(r"^\s*(\w+)\s*=\s*(.+?)\s*$", call, re.M))


@pytest.fixture(scope="module")
def agent_rendered() -> str:
    """The agent jobspec with the templatefile variables services.tf passes."""
    if not AGENT_JOBSPEC.exists():
        pytest.fail(f"{AGENT_JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    text = AGENT_JOBSPEC.read_text()
    for name, value in _templatefile_vars(_agent_job_call()).items():
        literal = re.fullmatch(r'"([^"$]*)"|(\d+)', value)
        if literal:
            text = text.replace("${" + name + "}", literal.group(1) or literal.group(2))
    return text


@pytest.fixture(scope="module")
def agent_env(agent_rendered: str) -> dict[str, str]:
    return dict(
        re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', _block(agent_rendered, r"^\s*env\s*\{"), re.M)
    )


def test_ai_secret_is_a_random_password() -> None:
    password = _block(_secrets_tf(), r'^resource "random_password" "openobserve_agent_secret"')
    length = re.search(r"length\s*=\s*(\d+)", password)
    assert length and int(length.group(1)) >= 32
    assert re.search(r"special\s*=\s*false", password)


def test_ai_secret_is_written_under_openobserves_prefix() -> None:
    kv = _block(_secrets_tf(), r'^resource "vault_kv_secret_v2" "openobserve_agent_secret"')
    assert re.search(r'name\s*=\s*"default/openobserve/agent"', kv)
    assert re.search(r"secret\s*=\s*random_password\.openobserve_agent_secret\.result", kv)


def test_ai_secret_and_bifrost_key_are_written_under_the_agents_prefix() -> None:
    kv = _block(_secrets_tf(), r'^resource "vault_kv_secret_v2" "openobserve_agent"')
    assert re.search(r'name\s*=\s*"default/openobserve-agent/agent"', kv)
    assert re.search(r"API_KEY\s*=\s*bifrost_virtual_key\.openobserve\.value", kv)
    assert re.search(r"INTERNAL_SECRET\s*=\s*random_password\.openobserve_agent_secret\.result", kv)


def test_ai_secret_and_key_appear_in_no_output() -> None:
    for path in DEPLOYMENTS.rglob("*.tf"):
        for output in re.findall(r'^output "[^"]+" \{.*?^\}', path.read_text(), re.M | re.S):
            assert "openobserve_agent" not in output, path
            assert "bifrost_virtual_key.openobserve" not in output, path


def test_agent_job_is_registered_from_its_jobspec() -> None:
    call = _agent_job_call()
    assert '"${path.module}/services/openobserve-agent.hcl"' in call
    assert re.search(r"agent_secret\s*=\s*vault_kv_secret_v2\.openobserve_agent\.path", call)


def test_agent_job_runs_on_jetson_with_host_networking_and_the_index_digest(
    agent_rendered: str,
) -> None:
    assert re.search(r'^job "openobserve-agent"', agent_rendered, re.M)
    constraint = _block(agent_rendered, r"^\s*constraint\s*\{")
    assert re.search(r'attribute\s*=\s*"\$\$\{attr\.unique\.hostname\}"', constraint)
    assert re.search(rf'value\s*=\s*"{AGENT_NODE}"', constraint)
    config = _block(agent_rendered, r"^\s*config\s*\{")
    assert re.search(r'driver\s*=\s*"podman"', agent_rendered)
    assert re.search(rf'image\s*=\s*"{re.escape(AGENT_IMAGE)}"', config)
    assert re.search(r'network_mode\s*=\s*"host"', config)
    assert "security_opt" not in agent_rendered


def test_agent_job_listens_on_its_static_port_with_a_health_check(
    agent_rendered: str, agent_env: dict[str, str]
) -> None:
    network = _block(agent_rendered, r"^\s*network\s*\{")
    assert re.search(rf"static\s*=\s*{AGENT_PORT}\b", network)
    assert agent_env["O2_AI_PORT"] == AGENT_PORT
    check = _block(agent_rendered, r"^\s*check\s*\{")
    assert re.search(r'type\s*=\s*"http"', check)
    assert re.search(r'path\s*=\s*"/health"', check)


def test_agent_job_waits_long_enough_for_a_first_start(agent_rendered: str) -> None:
    update = _block(agent_rendered, r"^\s*update\s*\{")
    deadline = re.search(r'healthy_deadline\s*=\s*"(\d+)m"', update)
    assert deadline and int(deadline.group(1)) >= 10


def test_agent_job_memory_is_a_hard_990_mb(agent_rendered: str) -> None:
    resources = _block(agent_rendered, r"^\s*resources\s*\{")
    assert re.search(r"cpu\s*=\s*1000\b", resources)
    assert re.search(r"memory\s*=\s*990\b", resources)
    assert "memory_max" not in agent_rendered


def test_agent_job_cannot_swap(agent_rendered: str) -> None:
    """Without memory_swap the cap limits RAM only: live, the agent pushed 4 GB
    into jetson's swap and never turned healthy. The spikes ran with
    --memory-swap equal to the cap."""
    config = _block(agent_rendered, r"^\s*config\s*\{")
    assert re.search(r'^\s*memory_swap\s*=\s*"990m"\s*$', config, re.M)


def test_agent_job_env_holds_the_gateway_and_traffic_settings(agent_env: dict[str, str]) -> None:
    assert {k: agent_env.get(k) for k in AGENT_ENV} == AGENT_ENV


def test_agent_job_sets_no_provider(agent_rendered: str) -> None:
    assert "O2_AI_PROVIDER" not in agent_rendered


def test_agent_secret_values_come_from_the_agents_vault_template(agent_rendered: str) -> None:
    assert "vault {}" in agent_rendered
    lines = _template_lines(agent_rendered)
    secret = '{{ with secret "${agent_secret}" }}'
    assert lines["O2_AI_API_KEY"] == f'"{secret}{{{{ .Data.data.API_KEY }}}}{{{{ end }}}}"'
    assert (
        lines["O2_INTERNAL_API_SECRET"]
        == f'"{secret}{{{{ .Data.data.INTERNAL_SECRET }}}}{{{{ end }}}}"'
    )
    template = _block(agent_rendered, r"^\s*template\s*\{")
    assert re.search(r'destination\s*=\s*"secrets/[^"]+\.env"', template)
    assert re.search(r"env\s*=\s*true", template)


def test_agent_secret_reaches_openobserve_from_its_vault_template(jobspec: str) -> None:
    lines = _template_lines(jobspec)
    secret = '{{ with secret "${agent_secret}" }}'
    assert lines["O2_AI_INTERNAL_SECRET"] == f'"{secret}{{{{ .Data.data.secret }}}}{{{{ end }}}}"'
    template = next(
        t
        for t in re.findall(r"^\s*template\s*\{.*?^\s{6}\}", jobspec, re.M | re.S)
        if "O2_AI_INTERNAL_SECRET" in t
    )
    assert re.search(r'destination\s*=\s*"secrets/[^"]+\.env"', template)
    assert re.search(r"env\s*=\s*true", template)
    assert re.search(
        r"agent_secret\s*=\s*vault_kv_secret_v2\.openobserve_agent_secret\.path", _job_call()
    )


def test_agent_secret_turns_ai_on_and_points_openobserve_at_the_agent(env: dict[str, str]) -> None:
    assert env["O2_AI_ENABLED"] == "true"
    assert env["O2_AGENT_URL"] == "${agent_url}"
    assert re.search(rf'agent_url\s*=\s*"{re.escape(AGENT_URL)}"', _job_call())


@pytest.mark.parametrize("name", AGENT_SECRET_NAMES)
def test_agent_secret_names_appear_only_in_their_template(name: str) -> None:
    """No env block, no .tf literal: each name is set by one template line."""
    hits = []
    for path in DEPLOYMENTS.rglob("*"):
        if path.suffix not in (".tf", ".hcl"):
            continue
        for line in path.read_text().splitlines():
            if re.search(rf"\b{name}\b", line):
                hits.append((path.name, line.strip()))
    assert len(hits) == 1, hits
    assert hits[0][1].startswith(f'{name}="{{{{ with secret "${{agent_secret}}" }}}}')


def test_agent_firewall_admits_only_openobserve_and_the_nodes_own_check() -> None:
    services = (APPS / "services.tf").read_text()
    firewall = _block(services, r"^\s*firewall_rules\s*=\s*\{")
    entry = _block(firewall, r"^\s*openobserve_agent\s*=\s*\{")
    assert re.search(r'host\s*=\s*"192\.168\.2\.46"', entry)
    assert re.search(r'ssh_user\s*=\s*"localstack"', entry)
    rules = set(re.findall(r'"(allow [^"]+)"', entry))
    assert rules == {
        f"allow from 192.168.2.29 to any port {AGENT_PORT} proto tcp",
        f"allow from 192.168.2.46 to any port {AGENT_PORT} proto tcp",
    }
