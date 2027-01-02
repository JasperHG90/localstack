"""OpenObserve alerts live as JSON in git and a script pushes them on every apply.

Loop ticket `openobserve-alerts`. Every Grafana rule but Tempo's and Bifrost's is an
OpenObserve PromQL alert that sends to Telegram. Grafana is gone since
`grafana-loki-removal`, so its rules are read from the frozen copy in
fixtures/grafana_parity.json. The API facts the fake below
copies come from spike:openobserve-alerts/3 against OpenObserve Enterprise
v1.2.0: templates and destinations are keyed by name and a second POST gets
400; alert names are not unique, so a second POST mints a new id; and a PUT of
an unchanged alert resets its silence window, so the push PUTs only on a change.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.fixtures.promql import evaluate, firing_labels, metric_names

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
ALERTS = APPS / "openobserve" / "alerts"
TELEGRAM = ALERTS / "telegram.json"
DIAGNOSTICIAN = ALERTS / "diagnostician.json"
GROUPS = {"cluster-health": 1, "retrieval-quality": 5}
PARITY = Path(__file__).resolve().parent / "fixtures" / "grafana_parity.json"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_alerts.sh"
BACKUPS = ALERTS / "backups.json"
# Rules for services that are gone.
REMOVED = {
    "BifrostGatewayDown",
    "BifrostMemoryHigh",
    "BifrostProviderDown",
    "BifrostProviderKeyDown",
    "CanaryRecallDrop",
    "CanaryStale",
    "EmbeddingModelDrift",
    "EmbeddingNormsUnstable",
    "NeighborOverlapRising",
    "PipelineRecallDrop",
    "RerankCanaryDrop",
    "RerankDemotesAnswers",
    "TempoMemoryHigh",
    "TempoOOMKilled",
    "TempoTracesDropped",
}
# Alerts written after Grafana left, so the parity fixture has no rule for
# them: each one's group file, severity and pending period.
NEW_ALERTS = {
    "AgentgatewayDown": ("cluster-health", "critical", "5m"),
    "AgentgatewayMemoryHigh": ("cluster-health", "warning", "10m"),
    "AgentgatewayOllamaKeyIdle": ("cluster-health", "warning", "10m"),
    "AgentgatewayProviderDown": ("cluster-health", "critical", "5m"),
    "AlloyDown": ("cluster-health", "warning", "10m"),
    "ClusterMaintainerDown": ("cluster-health", "critical", "5m"),
    "HermesDown": ("cluster-health", "critical", "5m"),
    "LocalModelProviderDown": ("cluster-health", "critical", "5m"),
    "OpenVikingQueueBlocked": ("cluster-health", "warning", "0s"),
    "OpenVikingQueueErrors": ("cluster-health", "warning", "0s"),
    "OpenVikingTaskStuck": ("cluster-health", "warning", "0s"),
}

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"
BOT_TOKEN = "123456:Invented-Bot-Token_for-tests"
CHAT_ID = "4242424242"

# The labels each metric carries beyond instance and job, where a rule names one.
USUAL_LABELS = {
    "node_cpu_seconds_total": {"instance", "job", "cpu", "mode"},
    "node_filesystem_avail_bytes": {"instance", "job", "mountpoint", "fstype", "device"},
    "node_filesystem_size_bytes": {"instance", "job", "mountpoint", "fstype", "device"},
    "nomad_client_allocs_memory_rss": {"instance", "job", "exported_job", "task"},
    "nomad_nomad_job_summary_running": {"instance", "job", "exported_job", "task_group"},
    "agentgateway_requests_total": {"instance", "job", "status", "caller", "upstream_key"},
    "openviking_queue_pending": {"instance", "job", "queue"},
    "openviking_queue_errors_total": {"instance", "job", "queue"},
    "openviking_queue_process_duration_seconds_count": {"instance", "job", "queue", "outcome"},
    "openviking_task_cancelling": {"instance", "job", "task_type"},
    "openviking_task_running": {"instance", "job", "task_type"},
}


def _grafana_rules() -> dict[str, tuple[str, dict[str, Any]]]:
    """Each Grafana rule by title, with its group's name, in the shape Grafana held it."""
    frozen: dict[str, dict[str, str]] = json.loads(PARITY.read_text())["alerts"]
    return {
        title: (
            r["group"],
            {
                "for": r["for"],
                "labels": {"severity": r["severity"], "component": r["component"]},
                "annotations": {"summary": r["summary"], "description": r["description"]},
            },
        )
        for title, r in frozen.items()
    }


def _alert_files() -> dict[str, list[dict[str, Any]]]:
    out = {}
    for group in GROUPS:
        path = ALERTS / f"{group}.json"
        if not path.exists():
            pytest.fail(f"{path.relative_to(REPO_ROOT)} does not exist")
        out[group] = json.loads(path.read_text())
    return out


def _alerts() -> dict[str, tuple[str, dict[str, Any]]]:
    """Each alert by name, with the group file it is in."""
    return {a["name"]: (group, a) for group, alerts in _alert_files().items() for a in alerts}


def _moved() -> list[str]:
    return sorted(set(_grafana_rules()) - REMOVED)


def _every_alert() -> list[str]:
    return sorted([*_moved(), *NEW_ALERTS])


def _expected(name: str) -> tuple[str, str, str]:
    """The group file, severity and pending period an alert should have."""
    if name in NEW_ALERTS:
        return NEW_ALERTS[name]
    group, rule = _grafana_rules()[name]
    return group, rule["labels"]["severity"], rule["for"]


def _promql(name: str) -> str:
    query: str = _alerts()[name][1]["query_condition"]["promql"]
    return query


def _seconds(duration: str) -> int:
    match = re.fullmatch(r"(\d+)([smh])", duration)
    assert match, duration
    return int(match[1]) * {"s": 1, "m": 60, "h": 3600}[match[2]]


# ---- telegram.json ----


def test_telegram_destination_and_template() -> None:
    doc = json.loads(TELEGRAM.read_text())
    destination, template = doc["destination"], doc["template"]
    assert destination["type"] == "http"
    assert destination["method"] == "post"
    assert destination["url"] == "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/sendMessage"
    assert destination["headers"] == {"Content-Type": "application/json"}
    assert destination["template"] == template["name"]
    assert template["type"] == "http"
    body = json.loads(template["body"])
    assert body == {
        "chat_id": "__TELEGRAM_CHAT_ID__",
        "text": "[OpenObserve] [{alert_status}] {alert_name}\n{alert_description}",
    }
    text = TELEGRAM.read_text()
    assert "parse_mode" not in text
    assert "{rows}" not in text
    assert not re.search(r"bot\d+:", text), "a bot token is written in the file"


# ---- diagnostician.json: critical alerts start a diagnosis (ADR 0077) ----


def _critical() -> dict[str, list[dict[str, Any]]]:
    return {
        file: [
            a
            for a in json.loads((ALERTS / f"{file}.json").read_text())
            if a["description"].startswith("[critical]")
        ]
        for file in (*GROUPS, "backups")
    }


def test_only_critical_alerts_go_to_the_diagnostician_after_telegram() -> None:
    """OpenObserve calls the destinations in order and waits for each, so the
    operator's own alert comes first (spike:alerts-trigger-diagnosis/3)."""
    critical = _critical()
    assert all(critical.values())
    assert sum(map(len, critical.values())) >= 18
    alerts = [a for path in ALERTS.glob("*.json") for a in json.loads(path.read_text())]
    alerts = [a for a in alerts if isinstance(a, dict)]
    assert len(alerts) > sum(map(len, critical.values()))
    second = json.loads(DIAGNOSTICIAN.read_text())["destination"]["name"]
    for alert in alerts:
        wanted = ["telegram"]
        if alert["description"].startswith("[critical]"):
            wanted.append(second)
        assert alert["destinations"] == wanted, alert["name"]


def test_the_diagnostician_destination_sends_a_valid_task_for_every_critical_alert() -> None:
    doc = json.loads(DIAGNOSTICIAN.read_text())
    destination, template = doc["destination"], doc["template"]
    assert destination["type"] == "http"
    assert destination["method"] == "post"
    assert destination["url"] == "http://127.0.0.1:18080/a2a/cluster-diagnostician"
    assert destination["headers"] == {"A2A-Version": "1.0", "Content-Type": "application/json"}
    assert destination["template"] == template["name"] != "telegram"
    assert template["type"] == "http"
    proxied = re.search(
        r"llm_proxy_ports = \{[^}]*\bopenobserve = (\d+)", (APPS / "services.tf").read_text()
    )
    assert proxied and f":{proxied[1]}/" in destination["url"]
    for alert in (a for alerts in _critical().values() for a in alerts):
        described = re.sub(r"\{(\w+)\}", r"the-\1", alert["description"])
        body = template["body"]
        for name, value in {
            "alert_status": "firing",
            "alert_name": alert["name"],
            "alert_trigger_time": "1798624915134193",
            "alert_description": described,
        }.items():
            body = body.replace("{" + name + "}", value)
        sent = json.loads(body)
        assert (sent["jsonrpc"], sent["method"]) == ("2.0", "SendMessage")
        assert "id" in sent
        message = sent["params"]["message"]
        assert message["role"] == "ROLE_USER" and message["messageId"]
        assert message["parts"] == [{"text": f"[firing] {alert['name']}\n{described}"}]


def test_a_critical_alert_names_its_labels_in_its_first_sentence() -> None:
    """The diagnosis names an alert by that sentence, so a label further on would
    leave two nodes looking the same."""
    for alert in (a for alerts in _critical().values() for a in alerts):
        labels = set(re.findall(r"\{\w+\}", alert["description"]))
        first = alert["description"].split(". ")[0]
        assert labels <= set(re.findall(r"\{\w+\}", first)), alert["name"]


# ---- the Terraform that runs the push ----


def _block(text: str, header: str) -> str:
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


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    return _block(services, r'^resource "terraform_data" "openobserve_alerts"')


def test_terraform_push_runs_on_every_apply_and_only_on_timestamp() -> None:
    triggers = re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", _push_resource(), re.M)
    assert triggers == ["timestamp()"]
    assert "input" not in _push_resource()


def test_terraform_push_waits_for_the_openobserve_job() -> None:
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _push_resource())
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_terraform_provisioner_runs_the_alert_script_on_the_alerts_folder() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_alerts.sh" in provisioner
    assert "scripts/openobserve_push_dashboards.sh" not in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert '"default/alerting/telegram"' in provisioner
    assert "openobserve/alerts" in provisioner
    assert re.search(r"TELEGRAM_CHAT_ID\s*=\s*var\.telegram_alert_chat_id", provisioner)


def test_terraform_chat_id_variable_is_declared_and_shown_in_the_example() -> None:
    assert 'variable "telegram_alert_chat_id"' in (APPS / "variables.tf").read_text()
    assert "telegram_alert_chat_id" in (APPS / "vars" / "prod.tfvars.example").read_text()


# ---- the alert files against the Grafana rules ----


def test_every_rule_for_a_live_service_has_exactly_one_alert() -> None:
    names = [a["name"] for alerts in _alert_files().values() for a in alerts]
    assert sorted(names) == _every_alert()
    assert len(names) == 20 + len(NEW_ALERTS)
    assert not set(names) & REMOVED


def test_every_rule_is_in_the_file_of_its_grafana_group() -> None:
    for name, (group, _) in _alerts().items():
        assert _expected(name)[0] == group, name


@pytest.mark.parametrize("name", _every_alert())
def test_alert_settings_match_its_grafana_rule(name: str) -> None:
    group, severity, pending = _expected(name)
    alert = _alerts()[name][1]
    trigger = alert["trigger_condition"]
    assert alert["pending_period_sec"] == _seconds(pending)
    assert trigger["silence"] == {"critical": 30, "warning": 240}[severity]
    assert trigger["frequency"] == GROUPS[group]
    assert trigger["frequency_type"] == "minutes"
    assert alert["query_condition"]["type"] == "promql"
    assert alert["query_condition"]["promql_multi_alert"] is True
    assert alert["notify_on_recovery"] is True
    assert alert["stream_type"] == "metrics"
    assert alert["stream_name"] == "up"
    assert "template" not in alert


# ---- descriptions, PromQL and conditions ----


def _words(text: str) -> set[str]:
    text = re.sub(r"\{\{\s*\$labels\.(\w+)\s*\}\}", r" \1 ", text)
    text = re.sub(r"\{\{.*?\}\}", " ", text)
    return set(re.findall(r"[a-z0-9]+", text.lower()))


@pytest.mark.parametrize("name", _moved())
def test_description_carries_severity_component_summary_and_description(name: str) -> None:
    """The template prints only {alert_description}, so it carries all of Grafana's
    text. Up to a fifth of the words may change where a value, a quote or a
    query had to be reworded."""
    rule = _grafana_rules()[name][1]
    description = _alerts()[name][1]["description"]
    labels = rule["labels"]
    assert description.startswith(f"[{labels['severity']}] [{labels['component']}] ")
    words = _words(description)
    for part in ("summary", "description"):
        grafana = _words(rule["annotations"][part])
        assert len(grafana & words) >= 0.8 * len(grafana), (part, sorted(grafana - words))


@pytest.mark.parametrize("name", list(NEW_ALERTS))
def test_new_alert_description_starts_with_severity_and_component(name: str) -> None:
    severity = _expected(name)[1]
    assert re.match(rf"\[{severity}\] \[\w+\] ", _alerts()[name][1]["description"])


@pytest.mark.parametrize("name", _every_alert())
def test_description_is_one_plain_line(name: str) -> None:
    """How OpenObserve escapes a description inside the JSON template is
    untested, and Telegram gets plain text."""
    description = _alerts()[name][1]["description"]
    for forbidden in ('"', "<", "&", "\n", "\\"):
        assert forbidden not in description, forbidden
    without_labels = re.sub(r"\{\w+\}", "", description)
    assert "{" not in without_labels and "}" not in without_labels


@pytest.mark.parametrize("name", _every_alert())
def test_description_names_only_labels_its_query_returns(name: str) -> None:
    """A label a series lacks prints as the literal {label}
    (spike:openobserve-alerts/6)."""
    named = set(re.findall(r"\{(\w+)\}", _alerts()[name][1]["description"]))
    shapes = firing_labels(_promql(name), USUAL_LABELS)
    assert shapes, f"{name}: the query never returns a series"
    for labels in shapes:
        assert named <= labels, (sorted(named - labels), _promql(name))


@pytest.mark.parametrize("name", _every_alert())
def test_promql_is_lowercase_without_bool_or_a_name_regex(name: str) -> None:
    query = _promql(name)
    for metric in metric_names(query):
        assert metric == metric.lower(), metric
    assert not re.search(r"\bbool\b", query)
    assert "__name__" not in query


@pytest.mark.parametrize("name", _every_alert())
def test_condition_matches_every_value_its_filtered_query_returns(name: str) -> None:
    """Each query filters, so an empty result means nothing fires and every
    series it returns should fire. They return 0 (up == 0), 1 (absent) or a
    non-negative reading past its threshold, so the condition is >= 0."""
    condition = _alerts()[name][1]["query_condition"]["promql_condition"]
    assert condition == {"column": "value", "operator": ">=", "value": 0}
    query = _promql(name)
    assert re.search(r"(==|!=|<|>)\s*[\w(.]|absent", query), "the query does not filter"


def test_local_model_provider_down_fires_once_on_any_of_its_three_failures() -> None:
    """The exporter down (up), oMLX not answering (omlx_up) or not ready
    (omlx_ready). All three share instance and job, so one outage is one alert."""
    query = _promql("LocalModelProviderDown")
    target = {"job": "omlx", "instance": "192.168.2.14:9101"}

    def reading(up: float, served: float, ready: float) -> list[tuple[str, dict[str, str], float]]:
        return [("up", target, up), ("omlx_up", target, served), ("omlx_ready", target, ready)]

    def fired(series: list[tuple[str, dict[str, str], float]]) -> int:
        result = evaluate(query, series)
        assert isinstance(result, list)
        return len(result)

    assert fired(reading(1.0, 1.0, 1.0)) == 0
    assert fired([("up", target, 0.0)]) == 1
    assert fired(reading(1.0, 0.0, 0.0)) == 1
    assert fired(reading(1.0, 1.0, 0.0)) == 1
    other = ("up", {"job": "agentgateway", "instance": "192.168.2.50:8091"}, 0.0)
    assert fired([*reading(1.0, 1.0, 1.0), other]) == 0


def test_cluster_maintainer_down_fires_for_each_agent_that_is_down() -> None:
    def agent(name: str, up: float) -> tuple[str, dict[str, str], float]:
        return ("up", {"job": "cluster_maintainer", "instance": name}, up)

    query = _promql("ClusterMaintainerDown")
    other = ("up", {"job": "omlx", "instance": "192.168.2.14:9101"}, 0.0)
    assert evaluate(query, [agent("orchestrator", 1.0), agent("diagnostician", 1.0), other]) == []
    down = evaluate(query, [agent("orchestrator", 1.0), agent("diagnostician", 0.0)])
    assert isinstance(down, list)
    assert [dict(labels)["instance"] for labels, _ in down] == ["diagnostician"]


Series = list[tuple[str, dict[str, str], float]]


def test_hermes_down_fires_for_each_group_of_the_two_jobs() -> None:
    groups = [("hermes", "hermes"), ("hermes", "tunnel"), ("hermes-runtime", "runtime")]

    def fired(down: list[tuple[str, str]]) -> list[tuple[str, str]]:
        counts = {group: 0.0 if group in down else 1.0 for group in groups}
        counts["openviking", "server"] = 0.0
        series = [
            (
                "nomad_nomad_job_summary_running",
                {"job": "nomad", "exported_job": job, "task_group": group},
                count,
            )
            for (job, group), count in counts.items()
        ]
        result = evaluate(_promql("HermesDown"), series)
        assert isinstance(result, list)
        found = [dict(labels) for labels, _ in result]
        return sorted((labels["exported_job"], labels["task_group"]) for labels in found)

    assert fired([]) == []
    for group in groups:
        assert fired([group]) == [group]
    assert fired(groups) == groups
    description = _alerts()["HermesDown"][1]["description"]
    assert "{exported_job}" in description
    assert "{task_group}" in description


def test_alloy_down_fires_only_for_an_up_node_without_alloy() -> None:
    def up(instance: str, value: float, job: str = "nomad") -> tuple[str, dict[str, str], float]:
        return ("up", {"job": job, "instance": instance}, value)

    def task(instance: str, job: str, name: str) -> tuple[str, dict[str, str], float]:
        labels = {"job": "nomad", "instance": instance, "exported_job": job, "task": name}
        return ("nomad_client_allocs_memory_rss", labels, 5e7)

    series = [
        up("firebat", 1.0),
        task("firebat", "alloy", "alloy"),
        up("ubuntu", 1.0),
        task("ubuntu", "prometheus", "prometheus"),
        task("ubuntu", "alloy", "nomad-allocs"),
        up("radxa-dragon-q6a", 0.0),
        up("hermes-macbook", 1.0),
        task("hermes-macbook", "macbook-observability", "alloy"),
        up("orange-pi-rv2", 1.0, job="node"),
    ]
    fired = evaluate(_promql("AlloyDown"), series)
    assert isinstance(fired, list)
    assert [dict(labels)["instance"] for labels, _ in fired] == ["ubuntu"]


def test_alloy_down_warns_after_ten_minutes_and_gives_the_fix() -> None:
    alert = _alerts()["AlloyDown"][1]
    assert alert["enabled"] is True
    assert alert["pending_period_sec"] == 600
    assert alert["destinations"] == ["telegram"]
    description = alert["description"]
    assert description.startswith("[warning] ")
    assert "{instance}" in description
    assert "`nomad job eval alloy`" in description
    assert "`nomad job eval macbook-observability`" in description


def _openviking(metric: str, label: str, values: dict[str, float], **more: str) -> Series:
    return [
        (metric, {"job": "openviking", label: name, **more}, float(v)) for name, v in values.items()
    ]


def _fired(name: str, label: str, series: Series) -> list[str]:
    result = evaluate(_promql(name), series)
    assert isinstance(result, list)
    return sorted(dict(labels)[label] for labels, _ in result)


def test_openviking_task_stuck_needs_an_hour_of_history() -> None:
    """`min_over_time` is above 0 on a series one minute old, so the value an hour
    ago has to be above 0 too. A task asked to cancel leaves `running`."""
    running, cancelling = "openviking_task_running", "openviking_task_cancelling"
    series = [
        *_openviking(running, "task_type", {"fs_rm": 1, "content_write": 0, "compile": 1}),
        *_openviking(f"{running} offset 1h", "task_type", {"fs_rm": 1, "content_write": 1}),
        *_openviking(cancelling, "task_type", {"fs_rm": 0, "add_resource": 1}),
        *_openviking(f"{cancelling} offset 1h", "task_type", {"add_resource": 1}),
    ]
    assert _fired("OpenVikingTaskStuck", "task_type", series) == ["add_resource", "fs_rm"]


def test_openviking_queue_errors_counts_a_queues_first_error() -> None:
    """The counter starts at its first error, where increase() reads 0, so a
    series that did not exist 30 minutes ago fires as well."""
    counter = "openviking_queue_errors_total"
    old = _openviking(f"{counter} offset 30m", "queue", {"Embedding": 9, "Semantic": 2})
    # One value is fed for increase() and for the bare counter alike.
    quiet = _openviking(counter, "queue", {"Embedding": 0, "Semantic": 0})
    assert _fired("OpenVikingQueueErrors", "queue", [*quiet, *old]) == []
    series = [*_openviking(counter, "queue", {"Embedding": 1, "Semantic": 0}), *old]
    assert _fired("OpenVikingQueueErrors", "queue", series) == ["Embedding"]
    born = _openviking(counter, "queue", {"ExternalTask": 1})
    assert _fired("OpenVikingQueueErrors", "queue", [*quiet, *old, *born]) == ["ExternalTask"]
    assert "unless last_over_time(" in _promql("OpenVikingQueueErrors")


def test_openviking_queue_blocked_counts_only_jobs_that_succeed() -> None:
    """`openviking_queue_processed_total` rises on a requeue, so an embedding
    outage would look like progress."""
    pending = "openviking_queue_pending"
    done = "openviking_queue_process_duration_seconds_count"
    waiting: dict[str, float] = {"Semantic": 5, "Embedding": 5, "Reindex": 5, "ContentWrite": 0}
    series = [
        *_openviking(pending, "queue", {**waiting, "AddResource": 5}),
        *_openviking(f"{pending} offset 1h", "queue", waiting),
        *_openviking(done, "queue", {"Semantic": 40, "Embedding": 0}, outcome="success"),
        *_openviking(done, "queue", {"Embedding": 25}, outcome="requeued"),
    ]
    assert _fired("OpenVikingQueueBlocked", "queue", series) == ["Embedding", "Reindex"]


def _answers(key: str, status: str, calls: float) -> tuple[str, dict[str, str], float]:
    labels = {"job": "agentgateway", "upstream_key": key, "status": status}
    return ("agentgateway_requests_total", labels, calls)


def test_agentgateway_provider_down_needs_errors_and_no_success() -> None:
    query = _promql("AgentgatewayProviderDown")
    down = [(frozenset({("upstream_key", "embark_api_key")}), 3.0)]
    assert evaluate(query, [_answers("embark_api_key", "503", 3.0)]) == down
    assert evaluate(query, [_answers("embark_api_key", "429", 3.0)]) == down
    assert evaluate(query, [_answers("embark_api_key", "503", 2.0)]) == [], "too few to tell"
    recovered = [_answers("embark_api_key", "503", 3.0), _answers("embark_api_key", "200", 1.0)]
    assert evaluate(query, recovered) == []
    assert evaluate(query, [_answers("embark_api_key", "400", 3.0)]) == []
    assert evaluate(query, [_answers("none", "403", 3.0)]) == []


@pytest.mark.parametrize("idle", ["ollama_key_personal", "ollama_key_second"])
def test_agentgateway_ollama_key_idle_names_the_silent_key(idle: str) -> None:
    """agentgateway retries on the other key and does not count the failed try,
    so a dead key shows only as one that answers nothing."""
    query = _promql("AgentgatewayOllamaKeyIdle")
    [other] = {"ollama_key_personal", "ollama_key_second"} - {idle}

    def fired(series: list[tuple[str, dict[str, str], float]]) -> list[str]:
        result = evaluate(query, series)
        assert isinstance(result, list)
        return [dict(labels)["upstream_key"] for labels, _ in result]

    assert fired([_answers(other, "200", 50.0)]) == [idle]
    assert fired([_answers(other, "200", 50.0), _answers(idle, "200", 0.0)]) == [idle]
    assert fired([_answers(other, "200", 50.0), _answers(idle, "200", 9.0)]) == []
    assert fired([_answers(other, "200", 5.0)]) == [], "too little traffic to tell"
    assert fired([]) == []


def test_trace_ingest_failing_fires_on_its_two_failure_cases_only() -> None:
    query = _promql("OpenObserveTraceIngestFailing")
    retrievals = ("openviking_retrieval_requests_total", {"job": "openviking"}, 12.0)
    traces = ("zo_ingest_records", {"job": "openobserve", "stream_type": "traces"}, 300.0)
    no_traces = ("zo_ingest_records", {"job": "openobserve", "stream_type": "traces"}, 0.0)
    errors = ("zo_ingest_errors", {"job": "openobserve"}, 3.0)
    no_errors = ("zo_ingest_errors", {"job": "openobserve"}, 0.0)

    assert evaluate(query, [retrievals, no_traces, no_errors])
    assert evaluate(query, [retrievals])
    assert evaluate(query, [retrievals, traces, errors])
    assert evaluate(query, [errors])
    assert evaluate(query, [retrievals, traces, no_errors]) == []
    assert evaluate(query, [no_traces, no_errors]) == []
    assert evaluate(query, []) == []


# ---- absence rules ----

PROMETHEUS_UP = ("up", {"job": "prometheus", "instance": "192.168.2.47:9090"}, 1.0)


def _up(job: str) -> tuple[str, dict[str, str], float]:
    return ("up", {"job": job, "instance": f"{job}:1"}, 1.0)


def _scrape_jobs() -> list[str]:
    return re.findall(r'up\{job="(\w+)"\}', _promql("ScrapeJobMissing"))


def test_absence_prometheus_down_reads_the_absence_of_its_own_up() -> None:
    """A dead Prometheus cannot remote-write up = 0, so only absence shows it."""
    query = _promql("PrometheusDown")
    assert re.fullmatch(r'absent_over_time\(up\{job="prometheus"\}\[\d+m\]\)', query)
    assert evaluate(query, []) == [(frozenset({("job", "prometheus")}), 1.0)]
    assert evaluate(query, [PROMETHEUS_UP]) == []


def test_absence_scrape_job_missing_names_the_missing_job() -> None:
    jobs = _scrape_jobs()
    named = {"node", "nomad", "consul", "haproxy", "postgres", "seaweedfs", "cluster_maintainer"}
    assert named <= set(jobs)
    present = [PROMETHEUS_UP, *(_up(j) for j in jobs if j != "node")]
    assert evaluate(_promql("ScrapeJobMissing"), present) == [(frozenset({("job", "node")}), 1.0)]
    assert evaluate(_promql("ScrapeJobMissing"), [*present, _up("node")]) == []


def test_absence_haproxy_down_fires_when_its_metric_is_absent() -> None:
    query = _promql("HAProxyDown")
    assert evaluate(query, [PROMETHEUS_UP])
    started = ("haproxy_process_start_time_seconds", {"job": "haproxy"}, 1.7e9)
    assert evaluate(query, [PROMETHEUS_UP, started]) == []


@pytest.mark.parametrize("name", ["ScrapeJobMissing", "HAProxyDown"])
def test_absence_rule_stays_quiet_while_prometheus_is_absent(name: str) -> None:
    """One Prometheus outage sends PrometheusDown alone, not one alert per job."""
    assert evaluate(_promql(name), []) == []


@pytest.mark.parametrize("name", ["ScrapeJobMissing", "HAProxyDown"])
def test_absence_gate_looks_back_no_further_than_the_rule(name: str) -> None:
    """The rule's own absence must not show before the gate's does, or the
    last scrape before Prometheus died fires it for one evaluation."""
    query = _promql(name)
    gate = re.search(r'unless on\(\) absent_over_time\(up\{job="prometheus"\}\[(\d+)m\]\)$', query)
    assert gate, query
    ranges = [int(m) for m in re.findall(r"\[(\d+)m\]", query[: gate.start()])]
    assert ranges and min(ranges) > int(gate[1])


def test_absence_rules_look_back_at_least_five_minutes() -> None:
    """remote_write sends in batches, so a shorter window sees gaps that are
    only delivery delay."""
    for name, (_, alert) in _alerts().items():
        query = alert["query_condition"]["promql"]
        assert "absent(" not in query, name
        for minutes in re.findall(r"absent_over_time\([^)]*\[(\d+)m\]\)", query):
            assert int(minutes) >= 5, name


# ---- backups.json: SQL alerts on the nomad log stream ----

# Each nightly job's alert, the success line it looks for and the task that
# prints it (loop ticket backup-missed-alert).
BACKUP_ALERTS = {
    "BackupPostgresMissed": ("backup-postgres: done", "upload"),
    "BackupS3Missed": ("backup-s3: done, exit 0", "sync"),
}


def _backup_alerts() -> dict[str, dict[str, Any]]:
    alerts: list[dict[str, Any]] = json.loads(BACKUPS.read_text())
    names = [a["name"] for a in alerts]
    assert len(names) == len(set(names)), names
    return {a["name"]: a for a in alerts}


def test_backup_missed_alerts_are_one_per_nightly_job() -> None:
    assert sorted(_backup_alerts()) == sorted(BACKUP_ALERTS)


@pytest.mark.parametrize("name", sorted(BACKUP_ALERTS))
def test_backup_missed_alert_fires_on_no_success_line_in_26_hours(name: str) -> None:
    """Zero matching rows fires under operator < 1 (spike:backup-missed-alert/1).
    Hourly with a day's silence costs under 0.5 s a run (spike:backup-missed-alert/2)."""
    marker, task = BACKUP_ALERTS[name]
    alert = _backup_alerts()[name]
    assert alert["stream_type"] == "logs"
    assert alert["stream_name"] == "nomad"
    assert alert["is_real_time"] is False
    assert alert["enabled"] is True
    assert alert["notify_on_recovery"] is True
    query = alert["query_condition"]
    assert query["type"] == "sql"
    sql = query["sql"]
    assert f"body LIKE '%{marker}%'" in sql
    assert f"task = '{task}'" in sql
    assert 'FROM "nomad"' in sql
    trigger = alert["trigger_condition"]
    assert trigger["period"] == 1560
    assert trigger["operator"] == "<"
    assert trigger["threshold"] == 1
    assert trigger["frequency"] == 60
    assert trigger["frequency_type"] == "minutes"
    assert trigger["silence"] == 1440


@pytest.mark.parametrize("name", sorted(BACKUP_ALERTS))
def test_backup_missed_alert_never_counts_without_having(name: str) -> None:
    """count(*) without HAVING returns one row even with no match, so the
    alert would never fire (spike:backup-missed-alert/1)."""
    sql = _backup_alerts()[name]["query_condition"]["sql"].lower()
    if "count(" in sql:
        assert "having" in sql, sql


@pytest.mark.parametrize("name", sorted(BACKUP_ALERTS))
def test_backup_missed_alert_description_is_one_plain_line(name: str) -> None:
    description = _backup_alerts()[name]["description"]
    assert description.startswith("[critical] [backup] ")
    for forbidden in ('"', "<", "&", "\n", "\\", "{", "}"):
        assert forbidden not in description, forbidden


BACKUP_SQL = {
    "BackupPostgresMissed": (
        'SELECT _timestamp, body FROM "nomad" '
        "WHERE body LIKE '%backup-postgres: done%' AND task = 'upload'"
    ),
    "BackupS3Missed": (
        'SELECT _timestamp, body FROM "nomad" '
        "WHERE body LIKE '%backup-s3: done, exit 0%' AND task = 'sync'"
    ),
}


@pytest.mark.parametrize("name", sorted(BACKUP_ALERTS))
def test_backup_missed_alert_description_points_at_alloy_down(name: str) -> None:
    """Without Alloy on ubuntu no success line arrives, so a good backup fires this too."""
    alert = _backup_alerts()[name]
    sentences = alert["description"].split(". ")
    assert any("AlloyDown" in s and "ubuntu" in s for s in sentences)
    assert alert["query_condition"]["sql"] == BACKUP_SQL[name]


# ---- the push script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line. The curl
# stand-in answers like OpenObserve v1.2.0: 401 unless the root login came in
# on stdin, templates and destinations keyed by name (a second POST refused),
# alerts given a new id on every POST, and stored objects carrying server fields.
_STUB = r"""#!__PYTHON__
import json, os, sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

state = Path(os.environ["STUB_STATE"])
name = Path(sys.argv[0]).name
with (state / "argv.jsonl").open("a") as log:
    log.write(json.dumps([name, *sys.argv[1:]]) + "\n")
args = sys.argv[1:]

def save(file, value):
    (state / file).write_text(json.dumps(value))

def load(file):
    return json.loads((state / file).read_text())

def mint():
    n = int((state / "next_id").read_text()) if (state / "next_id").exists() else 1000
    (state / "next_id").write_text(str(n + 1))
    return f"id{n}"

if name == "vault":
    fields = {
        "-field=email": os.environ["STUB_EMAIL"],
        "-field=password": os.environ["STUB_PASSWORD"],
        "-field=bot_token": os.environ["STUB_TOKEN"],
    }
    print(next(v for k, v in fields.items() if k in args))
elif name == "curl":
    url = next(a for a in args if a.startswith("http"))
    parts = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    if parts.path == "/healthz":
        sys.exit(0)
    config = sys.stdin.read() if "-K" in args else ""
    login = f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"'
    if login not in config:
        sys.exit(22)
    method = args[args.index("-X") + 1] if "-X" in args else "GET"
    body = None
    if "--data" in args:
        data = args[args.index("--data") + 1]
        body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
    with (state / "requests.jsonl").open("a") as log:
        request = {"method": method, "path": parts.path, "query": query, "body": body}
        log.write(json.dumps(request) + "\n")
    path = parts.path
    named = {"/api/default/alerts/templates": "templates.json",
             "/api/default/alerts/destinations": "destinations.json"}
    base, _, key = path.rpartition("/")
    if path in named:
        items = load(named[path])
        if method == "POST":
            if any(i["name"] == body["name"] for i in items):
                sys.exit(22)
            items.append({**body, "serverOnly": True})
            save(named[path], items)
        print(json.dumps(items))
    elif base in named:
        items = load(named[base])
        match = [i for i in items if i["name"] == key]
        if not match:
            sys.exit(22)
        if method == "PUT":
            items[items.index(match[0])] = {**body, "serverOnly": True}
            save(named[base], items)
        print(json.dumps(match[0]))
    elif path == "/api/v2/default/alerts":
        alerts = load("alerts.json")
        if method == "POST":
            alerts.append({**body, "id": mint(), "owner": os.environ["STUB_EMAIL"],
                           "last_triggered_at": None})
            save("alerts.json", alerts)
            print(json.dumps({"id": alerts[-1]["id"]}))
        else:
            needle = query.get("alert_name_substring", "")
            listed = [{"alert_id": a["id"], "name": a["name"], "enabled": a.get("enabled")}
                      for a in alerts if needle.lower() in a["name"].lower()]
            print(json.dumps({"list": listed}))
    elif base == "/api/v2/default/alerts":
        alerts = load("alerts.json")
        match = [a for a in alerts if a["id"] == unquote(key)]
        if not match:
            sys.exit(22)
        if method == "PUT":
            alerts[alerts.index(match[0])] = {**body, "id": match[0]["id"],
                                              "owner": match[0]["owner"],
                                              "last_triggered_at": None}
            save("alerts.json", alerts)
        print(json.dumps(match[0]))
    else:
        sys.exit(22)
"""


def _telegram_filled() -> dict[str, Any]:
    text = TELEGRAM.read_text()
    text = text.replace("__TELEGRAM_BOT_TOKEN__", BOT_TOKEN).replace(
        "__TELEGRAM_CHAT_ID__", CHAT_ID
    )
    filled: dict[str, Any] = json.loads(text)
    return filled


def _alert(name: str, description: str = "invented") -> dict[str, Any]:
    return {
        "name": name,
        "stream_type": "metrics",
        "stream_name": "up",
        "description": description,
        "query_condition": {"type": "promql", "promql": "up == 0", "promql_multi_alert": True},
        "trigger_condition": {"frequency": 1, "silence": 30},
    }


def _stored_alert(body: dict[str, Any], alert_id: str) -> dict[str, Any]:
    return {**body, "id": alert_id, "owner": ROOT_EMAIL, "last_triggered_at": "2026-12-09"}


class _Fake:
    def __init__(self, tmp_path: Path) -> None:
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        self.folder = tmp_path / "alerts"
        for directory in (self.bin, self.state, self.folder):
            directory.mkdir()
        self.seed(templates=[], destinations=[], alerts=[])
        (self.folder / "telegram.json").write_text(TELEGRAM.read_text())
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)

    def seed(self, **files: list[dict[str, Any]]) -> None:
        for name, value in files.items():
            (self.state / f"{name}.json").write_text(json.dumps(value))

    def stored(self, name: str) -> list[dict[str, Any]]:
        loaded: list[dict[str, Any]] = json.loads((self.state / f"{name}.json").read_text())
        return loaded

    def write_alerts(self, file: str, alerts: list[dict[str, Any]]) -> None:
        (self.folder / file).write_text(json.dumps(alerts))

    def run(self, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        for log in ("requests.jsonl", "argv.jsonl"):
            (self.state / log).unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "STUB_STATE": str(self.state),
            "STUB_EMAIL": ROOT_EMAIL,
            "STUB_PASSWORD": ROOT_PASSWORD,
            "STUB_TOKEN": BOT_TOKEN,
            "TELEGRAM_CHAT_ID": CHAT_ID,
            **(extra_env or {}),
        }
        return subprocess.run(
            [
                "bash",
                str(PUSH_SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                "default/alerting/telegram",
                str(self.folder),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def requests(self, method: str, prefix: str) -> list[dict[str, Any]]:
        path = self.state / "requests.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [
            r
            for r in map(json.loads, lines)
            if r["method"] == method and r["path"].startswith(prefix)
        ]

    def writes(self, prefix: str) -> list[dict[str, Any]]:
        return [*self.requests("POST", prefix), *self.requests("PUT", prefix)]


TEMPLATES = "/api/default/alerts/templates"
DESTINATIONS = "/api/default/alerts/destinations"
ALERTS_API = "/api/v2/default/alerts"


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def test_push_creates_a_missing_destination_and_template_with_the_secrets_filled_in(
    fake: _Fake,
) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [template] = fake.requests("POST", TEMPLATES)
    [destination] = fake.requests("POST", DESTINATIONS)
    assert template["body"] == _telegram_filled()["template"]
    assert destination["body"] == _telegram_filled()["destination"]
    assert BOT_TOKEN in destination["body"]["url"]
    assert not fake.requests("PUT", "/api/default/alerts/")


def test_push_creates_the_template_before_the_destination_that_names_it(fake: _Fake) -> None:
    fake.run()
    lines = (fake.state / "requests.jsonl").read_text().splitlines()
    posts = [json.loads(line)["path"] for line in lines if '"POST"' in line]
    assert posts.index(TEMPLATES) < posts.index(DESTINATIONS)


def test_push_creates_both_destinations_before_the_alerts_and_only_once(fake: _Fake) -> None:
    for path in ALERTS.glob("*.json"):
        (fake.folder / path.name).write_text(path.read_text())
    result = fake.run()
    assert result.returncode == 0, result.stderr
    lines = [json.loads(x) for x in (fake.state / "requests.jsonl").read_text().splitlines()]
    posts = [(r["path"], r["body"]) for r in lines if r["method"] == "POST"]
    templates = [body["name"] for path, body in posts if path == TEMPLATES]
    destinations = [body["name"] for path, body in posts if path == DESTINATIONS]
    assert sorted(templates) == sorted(destinations) == ["diagnostician", "telegram"]
    there: set[tuple[str, str]] = set()
    for path, body in posts:
        if path == DESTINATIONS:
            assert (TEMPLATES, body["template"]) in there
        if path == ALERTS_API:
            assert {(DESTINATIONS, name) for name in body["destinations"]} <= there
        there.add((path, body["name"]))
    second = fake.run()
    assert second.returncode == 0, second.stderr
    assert not fake.writes("/api/")


def test_push_leaves_a_matching_destination_and_template_alone(fake: _Fake) -> None:
    filled = _telegram_filled()
    fake.seed(
        templates=[{**filled["template"], "serverOnly": True}],
        destinations=[{**filled["destination"], "serverOnly": True}],
    )
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.writes(TEMPLATES)
    assert not fake.writes(DESTINATIONS)


def test_push_updates_a_differing_destination_and_template(fake: _Fake) -> None:
    filled = _telegram_filled()
    fake.seed(
        templates=[{**filled["template"], "body": "{}"}],
        destinations=[{**filled["destination"], "url": "https://api.telegram.org/botold/x"}],
    )
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("POST", TEMPLATES)
    assert not fake.requests("POST", DESTINATIONS)
    [template] = fake.requests("PUT", TEMPLATES)
    [destination] = fake.requests("PUT", DESTINATIONS)
    assert template["path"] == f"{TEMPLATES}/telegram"
    assert destination["path"] == f"{DESTINATIONS}/telegram"
    assert destination["body"] == filled["destination"]


def test_push_keeps_the_secret_token_and_root_password_off_command_lines_and_output(
    fake: _Fake,
) -> None:
    fake.write_alerts("cluster-health.json", [_alert("NodeDown")])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    argv = (fake.state / "argv.jsonl").read_text()
    for secret in (BOT_TOKEN, ROOT_PASSWORD):
        assert secret not in argv
        assert secret not in result.stdout
        assert secret not in result.stderr


def test_push_alert_posts_each_missing_alert_once(fake: _Fake) -> None:
    fake.write_alerts("cluster-health.json", [_alert("NodeDown"), _alert("ConsulDown")])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    posted = [r["body"]["name"] for r in fake.requests("POST", ALERTS_API)]
    assert sorted(posted) == ["ConsulDown", "NodeDown"]


def test_push_alert_matches_the_name_exactly(fake: _Fake) -> None:
    """The list's alert_name_substring is a substring match."""
    longer = _stored_alert(_alert("NodeDownSoon"), "id1")
    fake.seed(alerts=[longer])
    fake.write_alerts("cluster-health.json", [_alert("NodeDown")])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert [r["body"]["name"] for r in fake.requests("POST", ALERTS_API)] == ["NodeDown"]
    assert not fake.requests("PUT", ALERTS_API)


def test_push_alert_fails_when_two_alerts_have_the_name(fake: _Fake) -> None:
    body = _alert("NodeDown")
    fake.seed(alerts=[_stored_alert(body, "id1"), _stored_alert(body, "id2")])
    fake.write_alerts("cluster-health.json", [body])
    result = fake.run()
    assert result.returncode != 0
    assert "NodeDown" in result.stderr
    assert not fake.writes(ALERTS_API)


def test_push_alert_never_puts_an_unchanged_alert(fake: _Fake) -> None:
    """A PUT resets the silence window, so a firing alert would notify again."""
    body = _alert("NodeDown")
    fake.seed(alerts=[_stored_alert(body, "id1")])
    fake.write_alerts("cluster-health.json", [body])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.writes(ALERTS_API)


def test_push_alert_puts_a_changed_alert_by_its_id(fake: _Fake) -> None:
    fake.seed(alerts=[_stored_alert(_alert("NodeDown", "old text"), "id1")])
    fake.write_alerts("cluster-health.json", [_alert("NodeDown", "new text")])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("POST", ALERTS_API)
    [put] = fake.requests("PUT", ALERTS_API)
    assert put["path"] == f"{ALERTS_API}/id1"
    assert put["body"]["description"] == "new text"


def test_push_alert_twice_leaves_one_copy_of_every_alert_in_the_repo(fake: _Fake) -> None:
    for group in GROUPS:
        fake.write_alerts(f"{group}.json", json.loads((ALERTS / f"{group}.json").read_text()))
    first = fake.run()
    assert first.returncode == 0, first.stderr
    second = fake.run()
    assert second.returncode == 0, second.stderr
    names = [a["name"] for a in fake.stored("alerts")]
    assert sorted(names) == _every_alert()
    assert not fake.writes("/api/")


def test_push_backup_missed_sql_alerts_once_then_leaves_them_alone(fake: _Fake) -> None:
    fake.write_alerts("backups.json", json.loads(BACKUPS.read_text()))
    first = fake.run()
    assert first.returncode == 0, first.stderr
    posted = [r["body"]["name"] for r in fake.requests("POST", ALERTS_API)]
    assert sorted(posted) == sorted(BACKUP_ALERTS)
    second = fake.run()
    assert second.returncode == 0, second.stderr
    assert not fake.writes("/api/")
    assert sorted(a["name"] for a in fake.stored("alerts")) == sorted(BACKUP_ALERTS)
