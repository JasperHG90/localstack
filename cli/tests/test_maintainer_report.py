"""The way of the cluster maintainer's report: board, agentgateway, Hermes, Telegram.

Hermes's side was tried in the real image (spike:maintainer-reports-to-hermes/1).
"""

import re
from pathlib import Path
from typing import Any

import yaml

from tests.test_agentgateway import APPS, INFRA, REPO_ROOT, SERVICES, _block, _gateway

PATH = "/webhooks/cluster-maintainer"
BOARD = REPO_ROOT / "applications" / "cluster-maintainer"


def _webhook() -> dict[str, Any]:
    config = yaml.safe_load((SERVICES / "hermes" / "config.yaml").read_text())
    webhook: dict[str, Any] = config["gateway"]["platforms"]["webhook"]
    return webhook


def test_hermes_delivers_the_report_and_runs_no_model() -> None:
    webhook = _webhook()
    assert webhook["enabled"] is True
    assert webhook["extra"]["host"] == "127.0.0.1"
    assert webhook["extra"]["routes"] == {
        PATH.rsplit("/", 1)[1]: {
            "signature": "generic",
            "prompt": "{text}",
            "deliver": "telegram",
            "deliver_only": True,
            "mirror_to_session": True,
        }
    }


def test_the_gateway_passes_on_one_path_and_method(tmp_path: Path) -> None:
    backend = f"127.0.0.1:{_webhook()['extra']['port']}"
    routes = [r for r in _gateway(tmp_path)["routes"] if {"host": backend} in r["backends"]]
    assert len(routes) == 1
    assert routes[0]["matches"] == [{"path": {"exact": PATH}}]
    assert routes[0]["policies"] == {
        "authorization": {"rules": [{"require": 'request.method == "POST"'}]}
    }


def test_the_board_sends_it_there() -> None:
    live = yaml.safe_load((BOARD / "compose.live.yaml").read_text())["services"]
    url = live["orchestrator"]["environment"]["REPORT_URL"]
    assert url == f"https://agentgateway.lab.orangecluster.nl{PATH}"
    allowed = live["orchestrator-proxy"]["environment"]["ALLOWED_HOSTS"].split(",")
    assert "agentgateway.lab.orangecluster.nl:443" in allowed


def test_hermes_and_the_orchestrator_share_one_secret_and_no_other_program_has_it() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    source = "random_id.cluster_maintainer_report.b64_url"
    hermes = _block(secrets, 'resource "vault_kv_secret_v2" "hermes_maintainer_report" {')
    board = _block(secrets, 'resource "vault_kv_secret_v2" "cluster_maintainer" {')
    assert source in hermes
    assert f'each.key != "orchestrator" ? {{}} : {{ report-secret = {source} }}' in board
    assert secrets.count(source) == 2
    assert "WEBHOOK_SECRET={{ .Data.data.secret }}" in (SERVICES / "hermes.hcl").read_text()


def test_prometheus_keeps_the_metrics_of_the_work() -> None:
    config = (INFRA / "services" / "prometheus" / "prometheus.yml").read_text()
    report = (BOARD / "internal" / "orchestrator" / "report.go").read_text()
    names = set(re.findall(r"# TYPE (\w+) counter", report))
    assert names == {"cluster_maintainer_work_total", "cluster_maintainer_reports_total"}
    kept = next(line for line in config.splitlines() if "cluster_maintainer_tasks_total" in line)
    for name in names:
        assert re.search(rf"[(|]{name}[|)]", kept)
