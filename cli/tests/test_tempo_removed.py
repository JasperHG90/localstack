"""Tempo is gone: OpenObserve is the cluster's only trace store.

Eval rows r1, r3 and r4 of loop ticket `tempo-removal`. The operator ordered
Tempo removed on 2026-12-11, without the 7-day soak the stub planned.
"""

import re
import subprocess
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"

# A word "tempo", not tempfile, Temporal or contemporary.
TEMPO_WORD = re.compile(r"(?<![a-z])tempo(?![a-z])", re.I)
# Names of loop tickets, the spikes they cite and links to decision records,
# which stay as history.
HISTORY = re.compile(r"tempo-(to-openobserve|removal)|/decisions/\d{4}-[a-z0-9-]+", re.I)

SCANNED = ["deployments", "scripts", "cli", "docs", ".okf", "applications", "README.md"]
# History: decision records, the bundle's log, this test, the frozen record
# of Grafana's rules (which held Tempo's three) with the test that reads it, and
# the deck that tells how the cluster got here.
ALLOWED = (
    "docs/presentations/localstack-edge-cluster.html",
    ".okf/decisions/",
    ".okf/log.md",
    "cli/tests/test_tempo_removed.py",
    "cli/tests/fixtures/grafana_parity.json",
    "cli/tests/test_openobserve_alerts.py",
)


def _tf(root: Path) -> str:
    return "\n".join(path.read_text() for path in sorted(root.glob("*.tf")))


@pytest.mark.parametrize("root", [INFRA, APPS], ids=["infrastructure", "applications"])
def test_job_no_tempo_resource_in_either_root(root: Path) -> None:
    text = _tf(root)
    assert not re.search(r'^\s*resource\s+"\w+"\s+"tempo\w*"', text, re.M)
    assert "services/tempo.hcl" not in text


def test_job_tempo_jobspec_is_deleted() -> None:
    assert not (APPS / "services" / "tempo.hcl").exists()


def test_volume_no_tempo_data_host_volume() -> None:
    assert "tempo_data" not in _tf(INFRA)


def test_bucket_no_tempo_bucket_or_writer() -> None:
    storage = (APPS / "storage.tf").read_text()
    assert not re.search(r"^\s*tempo\s*=\s*\{", storage, re.M)
    assert '"name" = "tempo"' not in storage


def test_role_no_tempo_seaweedfs_role() -> None:
    services = (INFRA / "services.tf").read_text()
    keyless = re.search(r"seaweedfs_keyless_jobs\s*=\s*\{([^}]*)\}", services)
    assert keyless, "local.seaweedfs_keyless_jobs moved"
    assert not re.search(r"^\s*tempo\s*=", keyless.group(1), re.M)


def test_credential_no_tempo_seaweedfs_key_in_vault() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    creds = re.search(r'"seaweedfs_credentials"\s*\{\s*for_each\s*=\s*toset\(\[([^\]]*)\]', secrets)
    assert creds, "vault_kv_secret_v2.seaweedfs_credentials moved"
    assert '"tempo"' not in creds.group(1)


def test_firewall_no_tempo_entry_or_ports() -> None:
    services = (APPS / "services.tf").read_text()
    assert not re.search(r"^\s*tempo\s*=\s*\{", services, re.M)
    for port in ("3200", "4317", "4318"):
        assert not re.search(rf"to any port {port} proto", services), port


def test_prometheus_does_not_scrape_tempo() -> None:
    prometheus = (INFRA / "services" / "prometheus.hcl").read_text()
    assert "job_name: tempo" not in prometheus
    assert "192.168.2.47:3200" not in prometheus


def _tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", *SCANNED],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return [name for name in out.split("\0") if name and not name.startswith(ALLOWED)]


def test_mentions_of_tempo_are_only_history() -> None:
    offenders = []
    for name in _tracked_files():
        path = REPO_ROOT / name
        if not path.is_file():
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if TEMPO_WORD.search(HISTORY.sub("", line)):
                offenders.append(f"{name}:{number}")
    assert offenders == []
