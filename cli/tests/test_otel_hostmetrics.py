"""Drift tests: a system job sends six host metrics to OpenObserve with Alloy's
ingest-only token.

Eval rows r1 to r4 of loop ticket `openobserve-infra-views`. OpenObserve's
Infra > Hosts page reads OpenTelemetry hostmetrics names, which Alloy v1.19.2
cannot produce, so the OpenTelemetry Collector contrib image runs on every node
with only the hostmetrics receiver. Nomad's Vault policy lets a job read only
its own KV prefix, so the applications root copies Alloy's token to
`default/otel-hostmetrics/openobserve`.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENTS = REPO_ROOT / "deployments"
INFRA = DEPLOYMENTS / "infrastructure"
APPS = DEPLOYMENTS / "applications"
JOBSPEC = INFRA / "services" / "otel-hostmetrics.hcl"
CONFIG = INFRA / "services" / "otel-hostmetrics" / "config.yaml"

KV_NAME = "default/otel-hostmetrics/openobserve"
IMAGE = (
    "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib"
    "@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
)
SIX_METRICS = {
    "system.cpu.time",
    "system.cpu.load_average.15m",
    "system.memory.usage",
    "system.memory.utilization",
    "system.filesystem.usage",
    "system.network.io",
}
EXCLUDED_MOUNT_POINTS = {"^/run/.+", "^/var/lib/(docker|containers)/.+"}
EXCLUDED_FS_TYPES = set(
    "autofs binfmt_misc bpf cgroup cgroup2 configfs debugfs devpts devtmpfs fusectl hugetlbfs"
    " iso9660 mqueue nsfs proc procfs pstore rpc_pipefs securityfs selinuxfs squashfs sysfs"
    " tracefs tmpfs".split()
)


def _blocks(text: str, header: str) -> list[str]:
    """The bodies of every block whose opening line matches `header`, by brace depth."""
    bodies = []
    for match in re.finditer(header, text, re.M):
        start = text.index("{", match.start())
        depth = 0
        for i in range(start, len(text)):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                bodies.append(text[start + 1 : i])
                break
        else:
            pytest.fail(f"block {header!r} never closes")
    return bodies


def _block(text: str, header: str) -> str:
    bodies = _blocks(text, header)
    if len(bodies) != 1:
        pytest.fail(f"expected one block matching {header!r}, found {len(bodies)}")
    return bodies[0]


def _attr(body: str, name: str) -> str | None:
    match = re.search(rf'^\s*{name}\s*=\s*"((?:[^"\\]|\\.)*)"', body, re.M)
    return match.group(1) if match else None


@pytest.fixture(scope="module")
def jobspec() -> str:
    if not JOBSPEC.exists():
        pytest.fail(f"{JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def task(jobspec: str) -> str:
    return _block(jobspec, r'^\s*task "otel-hostmetrics"')


@pytest.fixture(scope="module")
def template(task: str) -> str:
    [body] = _blocks(task, r"^\s*template\s*\{")
    return body


@pytest.fixture(scope="module")
def raw_config(template: str) -> str:
    assert "${config_yaml}" in template, "the template does not render services.tf's config_yaml"
    return CONFIG.read_text()


@pytest.fixture(scope="module")
def config(raw_config: str) -> dict[str, Any]:
    """The collector config, with each Go template action replaced by its text."""
    parsed = yaml.safe_load(re.sub(r"\{\{.*?\}\}", "GO_TEMPLATE", raw_config))
    assert isinstance(parsed, dict)
    return parsed


@pytest.fixture(scope="module")
def scrapers(config: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = config["receivers"]["host_metrics"]["scrapers"]
    return found


def _kv() -> str:
    return _block(
        (INFRA / "secrets.tf").read_text(),
        r'^resource "vault_kv_secret_v2" "otel_hostmetrics_openobserve"',
    )


def _copy_resource() -> str:
    return _block(
        (APPS / "secrets.tf").read_text(),
        r'^resource "terraform_data" "openobserve_otel_hostmetrics_token"',
    )


# ---- r1: the token ----


def test_token_kv_placeholder_is_non_empty() -> None:
    kv = _kv()
    assert _attr(kv, "name") == KV_NAME
    token = re.search(r'token\s*=\s*"([^"]*)"', kv)
    assert token and token.group(1) and not token.group(1).startswith("o2oi_")


def test_token_kv_placeholder_ignores_changes_and_never_reads_back() -> None:
    kv = _kv()
    assert re.search(r"ignore_changes\s*=\s*\[\s*data_json\s*\]", kv)
    assert re.search(r"^\s*disable_read\s*=\s*true\s*$", kv, re.M)


def test_token_copy_runs_the_mint_script_with_the_alloy_name_and_new_path() -> None:
    provisioner = _block(_copy_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_mint_ingest_token.sh" in provisioner
    assert re.findall(r'"((?:[^"\\]|\\.)*)"', provisioner)[-2:] == [KV_NAME, "alloy"]
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner


def test_token_copy_runs_after_alloys_token_exists() -> None:
    """Two runs in parallel after a wipe would both POST, and the second gets 400."""
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _copy_resource())
    assert depends
    assert "terraform_data.openobserve_alloy_token" in {
        d.strip() for d in depends.group(1).split(",")
    }


def test_token_copy_runs_on_every_apply() -> None:
    assert re.search(r"^\s*triggers_replace\s*=\s*timestamp\(\)\s*$", _copy_resource(), re.M)


def test_token_copy_puts_no_secret_on_its_command_line() -> None:
    """The script reads both secrets from Vault itself and pipes the token into `vault kv patch`."""
    provisioner = _block(_copy_resource(), r'^\s*provisioner "local-exec"')
    assert ".result" not in provisioner
    assert "password" not in provisioner
    assert "o2oi_" not in provisioner


def test_token_kv_path_is_passed_into_the_config(raw_config: str) -> None:
    services = (INFRA / "services.tf").read_text()
    job_call = _block(services, r'^resource "nomad_job" "otel_hostmetrics"')
    assert "services/otel-hostmetrics.hcl" in job_call
    assert "config_yaml = local.otel_hostmetrics_config" in job_call
    assert re.search(
        r"otel_hostmetrics_config = trimspace\(templatefile\(\s*"
        r'"\$\{path\.module\}/services/otel-hostmetrics/config\.yaml",\s*'
        r"\{ openobserve_token_secret = vault_kv_secret_v2\.otel_hostmetrics_openobserve\.path \}",
        services,
    )
    assert '{{ with secret "${openobserve_token_secret}" }}' in raw_config


# ---- r2: the job ----


def test_system_job_named_for_its_kv_prefix(jobspec: str) -> None:
    assert re.search(r'^job "otel-hostmetrics"', jobspec, re.M)
    assert _attr(jobspec, "type") == "system"
    assert _attr(jobspec, "namespace") == "default"


def test_image_is_the_contrib_index_pinned_by_digest_alone(task: str) -> None:
    assert _attr(_block(task, r"^\s*config\s*\{"), "image") == IMAGE


def test_image_runs_as_its_default_user(task: str) -> None:
    assert not re.search(r"^\s*user\s*=", task, re.M)


def test_image_host_network_and_root_bound_read_only(task: str) -> None:
    config = _block(task, r"^\s*config\s*\{")
    assert _attr(config, "network_mode") == "host"
    volumes = re.search(r"volumes\s*=\s*\[([^\]]*)\]", config)
    assert volumes
    assert re.findall(r'"([^"]*)"', volumes.group(1)) == ["/:/hostfs:ro"]


def test_memory_is_a_hard_128_with_no_memory_max(task: str) -> None:
    resources = _block(task, r"^\s*resources\s*\{")
    assert re.search(r"^\s*memory\s*=\s*128\s*$", resources, re.M)
    assert "memory_max" not in task


def test_memory_gomemlimit_is_100mib(task: str) -> None:
    assert _attr(_block(task, r"^\s*env\s*\{"), "GOMEMLIMIT") == "100MiB"


# ---- r3: the receiver and its metrics ----


def test_metrics_come_from_one_host_metrics_receiver_at_hostfs(config: dict[str, Any]) -> None:
    assert list(config["receivers"]) == ["host_metrics"]
    assert config["receivers"]["host_metrics"]["root_path"] == "/hostfs"
    assert config["service"]["pipelines"]["metrics"]["receivers"] == ["host_metrics"]
    assert list(config["service"]["pipelines"]) == ["metrics"]


def test_metrics_enabled_are_exactly_the_six_the_hosts_page_reads(scrapers: dict[str, Any]) -> None:
    assert set(scrapers) == {"cpu", "load", "memory", "filesystem", "network"}
    enabled = {
        name
        for scraper in scrapers.values()
        for name, setting in scraper["metrics"].items()
        if setting["enabled"]
    }
    assert enabled == SIX_METRICS


def test_metrics_every_scraper_metric_is_set_explicitly(scrapers: dict[str, Any]) -> None:
    """A metric left out falls back to its default, which is on for most."""
    for scraper in scrapers.values():
        assert all(set(s) == {"enabled"} for s in scraper["metrics"].values())


def test_filesystem_includes_virtual_filesystems(scrapers: dict[str, Any]) -> None:
    assert scrapers["filesystem"]["include_virtual_filesystems"] is True


def test_filesystem_excludes_run_and_container_mounts(scrapers: dict[str, Any]) -> None:
    excluded = scrapers["filesystem"]["exclude_mount_points"]
    assert excluded["match_type"] == "regexp"
    assert set(excluded["mount_points"]) == EXCLUDED_MOUNT_POINTS


def test_filesystem_excludes_pseudo_filesystem_types(scrapers: dict[str, Any]) -> None:
    excluded = scrapers["filesystem"]["exclude_fs_types"]
    assert excluded["match_type"] == "strict"
    assert set(excluded["fs_types"]) == EXCLUDED_FS_TYPES


def test_metrics_disk_scraper_is_off(scrapers: dict[str, Any]) -> None:
    assert "disk" not in scrapers


# ---- r4: the pipeline, the resource attributes and the exporter ----


def test_pipeline_puts_memory_limiter_first(config: dict[str, Any]) -> None:
    assert config["service"]["pipelines"]["metrics"]["processors"] == [
        "memory_limiter",
        "resource/host",
        "batch",
    ]
    assert config["processors"]["memory_limiter"] == {
        "check_interval": "1s",
        "limit_mib": 100,
        "spike_limit_mib": 20,
    }


def test_resource_sets_host_name_from_the_nomad_node_and_os_type(
    config: dict[str, Any], raw_config: str
) -> None:
    attributes = {a["key"]: a for a in config["processors"]["resource/host"]["attributes"]}
    assert set(attributes) == {"host.name", "os.type"}
    assert attributes["os.type"]["value"] == "linux"
    assert all(a["action"] == "upsert" for a in attributes.values())
    assert re.search(r"key: host\.name, value: '\{\{ env \"node\.unique\.name\" \}\}'", raw_config)


def test_exporter_is_one_otlp_http_to_openobserve_with_basic_auth(config: dict[str, Any]) -> None:
    assert list(config["exporters"]) == ["otlp_http/openobserve"]
    exporter = config["exporters"]["otlp_http/openobserve"]
    assert exporter["endpoint"] == "http://192.168.2.29:5080/api/default"
    assert exporter["auth"] == {"authenticator": "basic_auth/openobserve"}
    assert config["service"]["pipelines"]["metrics"]["exporters"] == ["otlp_http/openobserve"]
    assert config["service"]["extensions"] == ["basic_auth/openobserve"]


def test_exporter_password_is_the_vault_token_rendered_into_secrets(
    raw_config: str, template: str
) -> None:
    assert (
        'password: \'{{ with secret "${openobserve_token_secret}" }}'
        "{{ .Data.data.token }}{{ end }}'" in raw_config
    )
    assert _attr(template, "destination") == "secrets/config.yaml"
    assert _attr(template, "change_mode") == "restart"


def test_exporter_collector_reads_the_config_from_secrets(task: str) -> None:
    assert '"--config=/secrets/config.yaml"' in _block(task, r"^\s*config\s*\{")


def test_exporter_and_receiver_use_current_component_names(config: dict[str, Any]) -> None:
    """0.166.0 logs a deprecation warning for each old alias."""
    names = {
        name.split("/")[0]
        for section in ("receivers", "exporters", "extensions")
        for name in config[section]
    }
    assert names == {"host_metrics", "otlp_http", "basic_auth"}
