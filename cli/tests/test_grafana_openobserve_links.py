"""Grafana links log lines to traces in OpenObserve and alerts when its ingestion fails.

Eval rows r3 (`-k derived`) and r4 (`-k alert`) of loop ticket
`tempo-to-openobserve`.

A derived field URL passes three expansions before Grafana uses it.
Terraform's templatefile turns `$${` into `${`, Nomad's jobspec parser does the
same inside the template heredoc, then Grafana's provisioning expands `${NAME}`
from its environment and turns `$$` into `$`. A URL that reaches provisioning
as `${__value.raw}` is expanded to an empty string, so it must reach it as
`$${__value.raw}`. The helpers below apply all three steps. The Nomad step was
checked with `nomad job run -output` on Nomad v2.0.4.
"""

import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA_SERVICES = REPO_ROOT / "deployments" / "infrastructure" / "services"
GRAFANA = INFRA_SERVICES / "grafana.hcl"
PROMETHEUS = INFRA_SERVICES / "prometheus.hcl"
ALERT_RULES = INFRA_SERVICES / "grafana" / "alert-rules.yaml"

OPENOBSERVE_UI = "https://openobserve.lab.orangecluster.nl"
OPENOBSERVE_METRICS = "192.168.2.29:5080"


def _templatefile(text: str) -> str:
    return text.replace("$${", "${")


def _nomad_jobspec(text: str) -> str:
    return text.replace("$${", "${")


def _grafana_provisioning(value: str) -> str:
    """Grafana 11's interpolateValue with an environment that defines nothing."""
    parts = value.split("$$")
    return "$".join(re.sub(r"\$\{[^}]*\}|\$\w+", "", part) for part in parts)


def _heredoc_with(text: str, marker: str) -> str:
    for match in re.finditer(r"data\s*=\s*<<-?(\w+)\n(.*?)\n\s*\1\s*$", text, re.S | re.M):
        if marker in match.group(2):
            return match.group(2)
    pytest.fail(f"no heredoc holds {marker!r}")


@pytest.fixture(scope="module")
def loki() -> dict[str, Any]:
    heredoc = _heredoc_with(GRAFANA.read_text(), "derivedFields:")
    rendered = _nomad_jobspec(_templatefile(heredoc))
    datasources = yaml.safe_load(rendered)["datasources"]
    [loki] = [d for d in datasources if d["uid"] == "loki"]
    found: dict[str, Any] = loki
    return found


def test_derived_fields_still_match_both_roads_into_loki(loki: dict[str, Any]) -> None:
    fields = loki["jsonData"]["derivedFields"]
    assert {(f["matcherType"], f["name"]) for f in fields} == {
        ("regex", "TraceID"),
        ("label", "TraceID (OTLP)"),
    }


def test_derived_fields_no_longer_point_at_tempo(loki: dict[str, Any]) -> None:
    for field in loki["jsonData"]["derivedFields"]:
        assert "datasourceUid" not in field, field["name"]


def test_derived_fields_open_the_trace_in_openobserve(loki: dict[str, Any]) -> None:
    for field in loki["jsonData"]["derivedFields"]:
        url = urlsplit(_grafana_provisioning(field["url"]))
        assert f"{url.scheme}://{url.netloc}" == OPENOBSERVE_UI, field["name"]
        # The route TraceDetails.vue reads in OpenObserve v1.2.0's UI.
        assert url.path == "/web/traces/trace-details", field["name"]
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        assert query["trace_id"] == "${__value.raw}", field["name"]
        assert query["stream"] == "default", field["name"]
        assert query["org_identifier"] == "default", field["name"]
        # Grafana's range is in milliseconds, OpenObserve's in microseconds.
        assert query["from"] == "${__from}000", field["name"]
        assert query["to"] == "${__to}000", field["name"]


# ---- r4: the scrape and the alert ----


def _scrape_jobs() -> list[dict[str, Any]]:
    rendered = _templatefile(_heredoc_with(PROMETHEUS.read_text(), "scrape_configs:"))
    rendered = re.sub(r"\{\{.*?\}\}", "x", rendered)
    jobs: list[dict[str, Any]] = yaml.safe_load(rendered)["scrape_configs"]
    return jobs


@pytest.fixture(scope="module")
def rules() -> dict[str, dict[str, Any]]:
    groups = yaml.safe_load(ALERT_RULES.read_text())["groups"]
    return {rule["title"]: rule for group in groups for rule in group["rules"]}


def _expr(rule: dict[str, Any]) -> str:
    return " ".join(d["model"]["expr"] for d in rule["data"] if d["datasourceUid"] == "prometheus")


def test_alert_source_prometheus_scrapes_openobserve_metrics() -> None:
    """/metrics is a basic route in v1.2.0, outside auth, and on by default."""
    [job] = [j for j in _scrape_jobs() if j["job_name"] == "openobserve"]
    assert job.get("metrics_path", "/metrics") == "/metrics"
    assert "basic_auth" not in job
    targets = [t for config in job["static_configs"] for t in config["targets"]]
    assert targets == [OPENOBSERVE_METRICS]


def test_alert_on_openobserve_trace_ingestion_exists(rules: dict[str, dict[str, Any]]) -> None:
    rule = rules["OpenObserveTraceIngestFailing"]
    expr = _expr(rule)
    assert 'zo_ingest_records{stream_type="traces"}' in expr
    assert "zo_ingest_errors" in expr
    assert rule["labels"]["component"] == "openobserve"


def test_alert_on_openobserve_goes_to_telegram_default(
    rules: dict[str, dict[str, Any]],
) -> None:
    """Rules name no contact point here: the notification policy sends every
    severity to telegram-default."""
    rule = rules["OpenObserveTraceIngestFailing"]
    assert "notification_settings" not in rule
    policy = yaml.safe_load(
        _templatefile(_heredoc_with(GRAFANA.read_text(), "policies:"))
        .replace("{{", "")
        .replace("}}", "")
    )["policies"][0]
    assert policy["receiver"] == "telegram-default"
    severity = rule["labels"]["severity"]
    routes = [r for r in policy["routes"] if f"severity = {severity}" in r["matchers"]]
    assert [r["receiver"] for r in routes] == ["telegram-default"]


def test_alert_tempo_traces_dropped_stays(rules: dict[str, dict[str, Any]]) -> None:
    assert "TempoTracesDropped" in rules


def test_alert_scrape_job_missing_covers_openobserve(rules: dict[str, dict[str, Any]]) -> None:
    assert 'absent(up{job="openobserve"})' in _expr(rules["ScrapeJobMissing"])
