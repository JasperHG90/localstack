"""The MacBook is watched like every other node (loop ticket macbook-observability).

The job's programs, metric names and mount points were read on the Mac in
spike:macbook-observability/1.
"""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.fixtures.promql import evaluate
from tests.test_otel_hostmetrics import SIX_METRICS

REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
SERVICES = INFRA / "services"
CONFIGS = SERVICES / "macbook-observability"
ROLE = REPO_ROOT / "bootstrap" / "roles" / "macos_node"
ALLOY = (CONFIGS / "config.alloy").read_text()
OPENOBSERVE = "http://192.168.2.29:5080/api/default"
NODE_NAME = '{{ env "node.unique.name" }}'
MAC = {"job": "node", "instance": "hermes-macbook", "node": "hermes-macbook"}
MOUNTS = ("/", *(f"/System/Volumes/{v}" for v in ("Data", "Preboot", "VM", "Update", "Data/home")))

Series = list[tuple[str, dict[str, str], float]]


@pytest.fixture(scope="module")
def job(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    values = {
        "otel_config": (CONFIGS / "otel.yaml").read_text(),
        "alloy_config": ALLOY,
        "nomad_alloc_targets_script": (SERVICES / "alloy" / "nomad_alloc_targets.py").read_text(),
        "openobserve_token_secret": "secret/data/token",
    }
    text = (SERVICES / "macbook-observability.hcl").read_text()
    for name, value in values.items():
        text = text.replace(f"${{{name}}}", value)
    path = tmp_path_factory.mktemp("job") / "job.hcl"
    path.write_text(text.replace("$${", "${"))
    out = subprocess.run(
        ["nomad", "job", "run", "-output", str(path)], capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    parsed: dict[str, Any] = json.loads(out.stdout)["Job"]
    return parsed


@pytest.fixture(scope="module")
def tasks(job: dict[str, Any]) -> dict[str, dict[str, Any]]:
    [group] = job["TaskGroups"]
    return {task["Name"]: task for task in group["Tasks"]}


def alloy_block(header: str) -> str:
    return ALLOY.split(f"{header} {{\n")[1].split("\n}\n")[0]


def alert(name: str) -> str:
    path = REPO_ROOT / "deployments/applications/openobserve/alerts/cluster-health.json"
    [query] = [
        a["query_condition"]["promql"] for a in json.loads(path.read_text()) if a["name"] == name
    ]
    assert isinstance(query, str)
    return query


def test_the_job_runs_natively_in_the_macbook_pool(
    job: dict[str, Any], tasks: dict[str, dict[str, Any]]
) -> None:
    assert job["NodePool"] == "macbook"
    assert set(tasks) == {"node-exporter", "otel-hostmetrics", "alloy", "nomad-allocs"}
    for task in tasks.values():
        assert task["Driver"] == "raw_exec"
        assert not task["User"]
    [group] = job["TaskGroups"]
    services = [
        *(group["Services"] or []),
        *(s for t in tasks.values() for s in t["Services"] or []),
    ]
    assert all(service["Provider"] == "nomad" for service in services)


def test_every_secret_is_rendered_into_the_secrets_folder(tasks: dict[str, dict[str, Any]]) -> None:
    templates = [t for task in tasks.values() for t in task["Templates"] or []]
    secret = [t for t in templates if "with secret" in t["EmbeddedTmpl"]]
    assert len(secret) == 2
    assert all(t["DestPath"].startswith("secrets/") for t in secret)
    for task in tasks.values():
        plain = json.dumps([task["Env"], task["Config"]])
        assert not re.search(r"with secret|Authorization|password", plain)


def test_the_three_programs_are_pinned_by_checksum(tasks: dict[str, dict[str, Any]]) -> None:
    defaults = yaml.safe_load((ROLE / "defaults/main.yml").read_text())
    programs = {p["name"]: p for p in defaults["macos_node_observability"]}
    assert set(programs) == {"node_exporter", "alloy", "otelcol-contrib"}
    for program in programs.values():
        assert re.fullmatch(r"[0-9a-f]{64}", program["sha256"])
        assert f"/v{program['version']}/" in program["url"]
        assert re.search(r"darwin[-_]amd64", program["url"])
    [image] = re.findall(r"grafana/alloy:v([\d.]+)", (SERVICES / "alloy.hcl").read_text())
    assert programs["alloy"]["version"] == image
    assert programs["otelcol-contrib"]["version"] == "0.166.0"
    steps = yaml.safe_load((ROLE / "tasks/main.yml").read_text())
    [download] = [
        s["ansible.builtin.get_url"]
        for s in steps
        if s.get("loop") == "{{ macos_node_observability }}" and "ansible.builtin.get_url" in s
    ]
    assert download["checksum"] == "sha256:{{ item.sha256 }}"
    run = {task["Config"]["command"] for task in tasks.values()}
    for name, program in programs.items():
        assert f"/opt/nomad/{name}-{program['version']}/{name}" in run


def prometheus() -> dict[str, Any]:
    text = (SERVICES / "prometheus" / "prometheus.yml").read_text()
    parsed: dict[str, Any] = yaml.safe_load(re.sub(r"\{\{.*?\}\}", "0", text))
    return parsed


def test_prometheus_scrapes_the_mac_as_hermes_macbook() -> None:
    jobs = {
        scrape["job_name"]: scrape["static_configs"]
        for scrape in prometheus()["scrape_configs"][:-1]
    }
    for name, port in (("node", 9100), ("nomad", 4646)):
        wanted = {"targets": [f"192.168.2.32:{port}"], "labels": {"node": "hermes-macbook"}}
        assert wanted in jobs[name]


def recorded(internal: float) -> Series:
    given = {"total": 100, "internal": internal, "purgeable": 10, "wired": 30, "compressed": 17}
    series: Series = [
        (f"node_memory_{name}_bytes", MAC, float(value)) for name, value in given.items()
    ]
    [group] = yaml.safe_load((SERVICES / "prometheus" / "rules.yml").read_text())["groups"]
    for rule in group["rules"]:
        result = evaluate(rule["expr"], series)
        assert isinstance(result, list)
        [(labels, value)] = result
        assert {k: v for k, v in labels if k != "__name__"} == MAC
        series.append((rule["record"], MAC, value))
    return series


def test_node_memory_high_fires_on_the_macs_recorded_memory() -> None:
    [rules] = prometheus()["rule_files"]
    assert f'destination   = "{rules.lstrip("/")}"' in (SERVICES / "prometheus.hcl").read_text()
    made = {name: value for name, _, value in recorded(60)}
    assert made["node_memory_MemTotal_bytes"] == 100
    assert made["node_memory_MemAvailable_bytes"] == 3

    def fired(internal: float) -> int:
        lowered = [(name.lower(), labels, value) for name, labels, value in recorded(internal)]
        result = evaluate(alert("NodeMemoryHigh"), lowered)
        assert isinstance(result, list)
        return len(result)

    assert (fired(60), fired(50)) == (1, 0)


def test_node_disk_low_fires_once_for_the_macs_disk(tasks: dict[str, dict[str, Any]]) -> None:
    flag = "--collector.filesystem.mount-points-exclude="
    [exclude] = [
        a.removeprefix(flag) for a in tasks["node-exporter"]["Config"]["args"] if a.startswith(flag)
    ]
    left = [mount for mount in MOUNTS if not re.search(exclude, mount)]
    assert left == ["/"]
    series: Series = []
    for mount in left:
        labels = MAC | {"mountpoint": mount, "fstype": "apfs", "device": "/dev/disk1s5s1"}
        series += [
            ("node_filesystem_avail_bytes", labels, 5.0),
            ("node_filesystem_size_bytes", labels, 100.0),
        ]
    result = evaluate(alert("NodeDiskLow"), series)
    assert isinstance(result, list)
    assert len(result) == 1


def test_the_battery_serial_number_is_not_exported(tasks: dict[str, dict[str, Any]]) -> None:
    assert "--no-collector.powersupplyclass" in tasks["node-exporter"]["Config"]["args"]


def test_the_collector_sends_the_six_hosts_page_metrics() -> None:
    text = (CONFIGS / "otel.yaml").read_text()
    config = yaml.safe_load(re.sub(r"\{\{.*?\}\}", "GO_TEMPLATE", text))
    receiver = config["receivers"]["host_metrics"]
    assert "root_path" not in receiver
    metrics = {
        name: setting["enabled"]
        for scraper in receiver["scrapers"].values()
        for name, setting in scraper["metrics"].items()
    }
    assert {name for name, enabled in metrics.items() if enabled} == SIX_METRICS
    linux = (SERVICES / "otel-hostmetrics" / "config.yaml").read_text()
    assert set(metrics) == set(re.findall(r"^\s+(system\.[\w.]+): \{enabled", linux, re.M))
    attributes = {a["key"]: a["value"] for a in config["processors"]["resource/host"]["attributes"]}
    assert attributes == {"os.type": "darwin", "host.name": "GO_TEMPLATE"}
    assert f"key: host.name, value: '{NODE_NAME}'" in text
    [exporter] = config["service"]["pipelines"]["metrics"]["exporters"]
    assert config["exporters"][exporter]["endpoint"] == OPENOBSERVE


def labels_from(path: str, component: str) -> dict[str, str]:
    """What the relabel rules of `component` take from the path."""
    rule = r'regex\s+= "(.+)"\s+target_label\s+= "(\w+)"\s+replacement\s+= "\$1"'
    found = {}
    for regex, label in re.findall(rule, alloy_block(f'discovery.relabel "{component}"')):
        if match := re.fullmatch(regex.replace("\\\\", "\\"), path):
            found[label] = match[1]
    return found


def exported(receiver: str) -> str:
    """The exporter that otelcol.receiver.loki leads to."""
    batch = alloy_block(f'otelcol.receiver.loki "{receiver}"')
    assert f"logs = [otelcol.processor.batch.{receiver}.input]" in batch
    batch = alloy_block(f'otelcol.processor.batch "{receiver}"')
    assert f"logs = [otelcol.exporter.otlphttp.{receiver}.input]" in batch
    return alloy_block(f'otelcol.exporter.otlphttp "{receiver}"')


def test_task_logs_reach_the_nomad_stream_with_the_usual_columns(
    tasks: dict[str, dict[str, Any]],
) -> None:
    path = "/opt/nomad/data/alloc/ID/alloc/logs/hermes.stdout.0"
    files = alloy_block('local.file_match "nomad_alloc"')
    [pattern] = re.findall(r'__path__ = "(.+)"', files)
    assert Path(path).match(pattern)
    assert re.search(r'job\s+= "nomad"', files)
    assert f'host     = "{NODE_NAME}"' in files
    wanted = {"alloc_id": "ID", "task": "hermes", "stream": "stdout"}
    assert labels_from(path, "nomad_alloc") == wanted

    assert "loki.enrich.nomad_job.receiver" in alloy_block('loki.source.file "nomad_alloc"')
    enrich = alloy_block('loki.enrich "nomad_job"')
    assert re.search(r'target_match_label = "alloc_id"', enrich)
    assert re.search(r'labels_to_copy\s+= \["nomad_job"\]', enrich)
    assert "loki.process.nomad_trace_id.receiver" in enrich
    assert tasks["nomad-allocs"]["Env"]["TARGETS_FILE"] == "${NOMAD_ALLOC_DIR}/nomad_allocs.json"
    assert '{{ env "NOMAD_ALLOC_DIR" }}/nomad_allocs.json' in ALLOY
    policy = (INFRA / "machine_roles.tf").read_text()
    policy = policy.split('resource "nomad_acl_policy" "macbook_nomad_allocs"')[1].split("\n}\n")[0]
    for name, value in (
        ("job_id", "macbook-observability"),
        ("group", "observability"),
        ("task", "nomad-allocs"),
    ):
        assert re.search(rf'{name}\s+= "{value}"', policy)
    assert re.findall(r"capabilities = \[(.*)\]", policy) == ['"read-job"']

    assert "otelcol.receiver.loki.nomad.receiver" in alloy_block('loki.process "nomad_trace_id"')
    assert '"stream-name" = "nomad"' in exported("nomad")


def test_agent_logs_reach_the_journal_stream_with_a_unit() -> None:
    files = alloy_block('local.file_match "agents"')
    [pattern] = re.findall(r'__path__ = "(.+)"', files)
    units = set()
    for agent in ("nomad", "sandbox"):
        path = f"/opt/nomad/log/nl.orangecluster.{agent}.log"
        assert Path(path).match(pattern)
        units.add(labels_from(path, "agents")["unit"])
    assert units == {"nl.orangecluster.nomad", "nl.orangecluster.sandbox"}
    assert re.search(r'job\s+= "journald"', files)
    for label in ("host    ", "nodename"):
        assert f'{label} = "{NODE_NAME}"' in files
    source = alloy_block('loki.source.file "agents"')
    assert "otelcol.receiver.loki.journal.receiver" in source
    assert '"stream-name" = "journal"' in exported("journal")
    assert "loki.source.journal" not in ALLOY


def test_otlp_listens_on_loopback_only() -> None:
    receiver = alloy_block('otelcol.receiver.otlp "default"')
    grpc, http = receiver.split("  http {")
    assert re.findall(r'endpoint = "(.+)"', grpc) == ["127.0.0.1:4319"]
    assert re.findall(r'endpoint = "(.+)"', http) == ["127.0.0.1:4320"]
    assert "traces = [otelcol.processor.batch.default.input]" in receiver
    batch = alloy_block('otelcol.processor.batch "default"')
    assert "traces = [otelcol.exporter.otlphttp.openobserve.input]" in batch
    assert f'endpoint = "{OPENOBSERVE}"' in alloy_block('otelcol.exporter.otlphttp "openobserve"')
