"""The way of the cluster maintainer's reports: board, agentgateway, Hermes, Telegram.

Hermes's side was tried in the real image (spike:maintainer-reports-to-hermes/1 and
spike:alerts-trigger-diagnosis/1).
"""

import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from tests.test_agentgateway import APPS, INFRA, REPO_ROOT, SERVICES, _block, _gateway

PATH = "/webhooks/cluster-maintainer"
DIAGNOSIS = "/webhooks/cluster-diagnostician"
SECRET = "DIAGNOSIS_WEBHOOK_SECRET"
BOARD = REPO_ROOT / "applications" / "cluster-maintainer"
PLAYBOOK = REPO_ROOT / "bootstrap" / "playbooks" / "configure_cluster_maintainer.yml"


def _webhook() -> dict[str, Any]:
    config = yaml.safe_load((SERVICES / "hermes" / "config.yaml").read_text())
    webhook: dict[str, Any] = config["gateway"]["platforms"]["webhook"]
    return webhook


def test_hermes_delivers_the_report_and_runs_no_model() -> None:
    webhook = _webhook()
    assert webhook["enabled"] is True
    assert webhook["extra"]["host"] == "127.0.0.1"
    assert webhook["extra"]["routes"][PATH.rsplit("/", 1)[1]] == {
        "signature": "generic",
        "prompt": "{text}",
        "deliver": "telegram",
        "deliver_only": True,
        "mirror_to_session": True,
    }


def test_hermes_delivers_a_diagnosis_without_remembering_it() -> None:
    """A model wrote it from the logs, and Hermes stores a mirrored text as the
    operator's own words (ADR 0077)."""
    routes = _webhook()["extra"]["routes"]
    others = {"github-triage"}  # test_hermes_github_triage.py
    assert set(routes) - others == {PATH.rsplit("/", 1)[1], DIAGNOSIS.rsplit("/", 1)[1]}
    route = dict(routes[DIAGNOSIS.rsplit("/", 1)[1]])
    assert route.pop("secret")
    assert route == {
        "signature": "generic",
        "prompt": "{text}",
        "deliver": "telegram",
        "deliver_only": True,
    }


def test_the_diagnosis_route_has_a_secret_of_its_own() -> None:
    """Terraform and then Nomad each take one dollar off, and Hermes reads the rest."""
    route = _webhook()["extra"]["routes"][DIAGNOSIS.rsplit("/", 1)[1]]
    assert route["secret"] == f"$$${{env:{SECRET}}}"

    secrets = (APPS / "secrets.tf").read_text()
    source = "random_id.cluster_diagnosis_report.b64_url"
    assert "byte_length = 32" in _block(
        secrets, 'resource "random_id" "cluster_diagnosis_report" {'
    )
    assert source in _block(secrets, 'resource "vault_kv_secret_v2" "hermes_diagnosis_report" {')
    board = _block(secrets, 'resource "vault_kv_secret_v2" "cluster_maintainer" {')
    assert f'each.key != "diagnostician" ? {{}} : {{ report-secret = {source} }}' in board
    assert secrets.count(source) == 2

    job = (SERVICES / "hermes.hcl").read_text()
    read = '{{- with secret "${diagnosis_report_secret}" }}'
    assert job.count(f"{read}\n{SECRET}={{{{ .Data.data.secret }}}}") == 1
    given = re.search(r"diagnosis_report_secret\s+= (.*)", (APPS / "services.tf").read_text())
    assert given and given[1] == "vault_kv_secret_v2.hermes_diagnosis_report.path"

    base = yaml.safe_load((BOARD / "compose.yaml").read_text())["services"]
    assert base["diagnostician"]["environment"]["REPORT_SECRET_FILE"] == "/secrets/report-secret"
    [play] = yaml.safe_load(PLAYBOOK.read_text())
    [sort] = [t for t in play["tasks"] if t["name"] == "Sort the credentials by program"]
    copied = sort["ansible.builtin.set_fact"]["credentials"]
    assert re.search(r"\(found\.diagnostician\s*\|[^+]*'program': 'diagnostician'", copied)


def _start_script() -> str:
    """The start script as Nomad writes it."""
    job = (SERVICES / "hermes.hcl").read_text()
    found: list[str] = re.findall(
        r'data\s+= <<-EOT\n((?:(?!EOT).)*?)\s+EOT\n\s+destination = "local/start-hermes.sh"',
        job,
        re.S,
    )
    [body] = found
    return body


def test_hermes_does_not_start_without_the_diagnosis_secret(tmp_path: Path) -> None:
    """Unset, Hermes takes the text from git as the secret. Empty, its webhook does
    not start, and the maintainer's reports stop too (spike:alerts-trigger-diagnosis/1)."""
    (tmp_path / "src").mkdir()
    token = tmp_path / "token"
    token.write_text("x")
    script = tmp_path / "start.sh"
    body = _start_script().replace("${github_token_file}", str(token))
    body = body.replace("${hermes_install}", str(tmp_path))
    script.write_text(body.replace("/opt/data", str(tmp_path)))
    for name, line in {"hermes": 'echo "started: $*"', "python": ":"}.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{line}\n")
        (tmp_path / name).chmod(0o755)

    def start(**env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(script)],
            env={
                "PATH": f"{tmp_path}:/usr/bin:/bin",
                "GITHUB_TRIAGE_WEBHOOK_SECRET": "a-Real_value",
                **env,
            },
            capture_output=True,
            text=True,
            timeout=30,
        )

    for env in ({}, {SECRET: ""}, {SECRET: f"${{env:{SECRET}}}"}):
        refused = start(**env)
        assert refused.returncode != 0, env
        assert "started" not in refused.stdout
        assert SECRET in refused.stderr
    started = start(**{SECRET: "a-Real_value"})
    assert (started.returncode, started.stdout) == (0, "started: gateway run\n"), started.stderr


def _webhook_routes(tmp_path: Path) -> dict[str, dict[str, Any]]:
    backend = f"127.0.0.1:{_webhook()['extra']['port']}"
    found = [r for r in _gateway(tmp_path)["routes"] if {"host": backend} in r["backends"]]
    return {route["name"]: route for route in found}


def test_the_gateway_passes_on_one_path_and_method(tmp_path: Path) -> None:
    route = _webhook_routes(tmp_path)["hermes-maintainer-report"]
    assert route["matches"] == [{"path": {"exact": PATH}}]
    assert route["policies"] == {
        "authorization": {"rules": [{"require": 'request.method == "POST"'}]}
    }


def test_the_gateway_passes_a_diagnosis_on_one_path_and_method(tmp_path: Path) -> None:
    found = _webhook_routes(tmp_path)
    assert [m for r in found.values() for m in r["matches"]] == [
        {"path": {"exact": PATH}},
        {"path": {"exact": DIAGNOSIS}},
        {"path": {"exact": "/webhooks/github-triage"}},
    ]
    maintainer, diagnosis = found["hermes-maintainer-report"], found["hermes-diagnosis-report"]
    assert diagnosis["policies"] == maintainer["policies"]
    live = yaml.safe_load((BOARD / "compose.live.yaml").read_text())["services"]
    url = live["diagnostician"]["environment"]["REPORT_URL"]
    assert url == f"https://agentgateway.lab.orangecluster.nl{DIAGNOSIS}"
    allowed = live["diagnostician-proxy"]["environment"]["ALLOWED_HOSTS"].split(",")
    assert "agentgateway.lab.orangecluster.nl:443" in allowed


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
    assert "\nWEBHOOK_SECRET={{ .Data.data.secret }}" in (SERVICES / "hermes.hcl").read_text()


def test_prometheus_keeps_the_metrics_of_the_work() -> None:
    config = (INFRA / "services" / "prometheus" / "prometheus.yml").read_text()
    report = (BOARD / "internal" / "orchestrator" / "report.go").read_text()
    names = set(re.findall(r"# TYPE (\w+) counter", report))
    assert names == {"cluster_maintainer_work_total", "cluster_maintainer_reports_total"}
    kept = next(line for line in config.splitlines() if "cluster_maintainer_tasks_total" in line)
    for name in names:
        assert re.search(rf"[(|]{name}[|)]", kept)
