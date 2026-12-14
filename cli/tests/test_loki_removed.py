"""Loki is gone: OpenObserve is the cluster's only log store.

Eval rows r1, r2 and r3 of loop ticket `loki-removal`. The operator ordered
Loki removed on 2026-12-11, consenting to the loss of its 30 days of logs.
"""

import re
import subprocess
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"
ALLOY = INFRA / "services" / "alloy.hcl"

LOKI_WORD = re.compile(r"(?<![a-z0-9])loki(?![a-z0-9])", re.I)
# Not Loki the service: Alloy's log components (loki.source.file,
# otelcol.receiver.loki, ...), names of loop tickets and spikes, links to
# decision records.
NOT_THE_SERVICE = re.compile(
    r"\bloki\\?\.[a-z_]+|receiver\\?\.loki\b|loki_attribute_labels"
    r"|[\w-]*-loki-[\w-]*|[\w-]+-loki\b|\bloki-[\w-]+"
    r"|/decisions/\d{4}-[a-z0-9-]+",
    re.I,
)
# A past-tense verb within a few words of "Loki" marks the line as history.
_PAST = r"\b(?:was|were|used to|removed|retired|until|had|ran)\b"
PAST_TENSE = re.compile(
    rf"(?<![a-z0-9])loki.{{0,60}}?{_PAST}|{_PAST}.{{0,60}}?(?<![a-z0-9])loki", re.I
)

SCANNED = ["deployments", "scripts", "cli", "docs", ".okf", "applications", "README.md"]
# History: decision records, the bundle's log, the retired MinIO page, this
# test, captured fixtures and TUI snapshots, and the frozen record of
# Grafana's panels with the tests that read it, and the deck that tells how
# the cluster got here.
ALLOWED = (
    "docs/presentations/localstack-edge-cluster.html",
    ".okf/decisions/",
    ".okf/log.md",
    ".okf/components/minio.md",
    "cli/tests/test_loki_removed.py",
    "cli/tests/fixtures/capture/",
    "cli/tests/fixtures/grafana_parity.json",
    "cli/tests/__snapshots__/",
    "cli/tests/test_openobserve_dashboards.py",
)
# Stale on purpose: editing either is a write to a running system. The first
# is template data in embark's jobspec (an edit restarts embark), the second
# sits in the deploy policy's rules_hcl heredoc (an edit rewrites the policy).
KEPT_LINES = {
    ("deployments/applications/services/embark/config.toml", "Alloy ships these lines to Loki"),
    (
        "deployments/infrastructure/machine_roles.tf",
        "(hermes, loki, prometheus, seaweedfs, grafana",
    ),
}


def _tf(root: Path) -> str:
    return "\n".join(path.read_text() for path in sorted(root.glob("*.tf")))


@pytest.mark.parametrize("root", [INFRA, APPS], ids=["infrastructure", "applications"])
def test_job_no_loki_resource_in_either_root(root: Path) -> None:
    text = _tf(root)
    assert not re.search(r'^\s*resource\s+"\w+"\s+"loki\w*"', text, re.M)
    assert "services/loki.hcl" not in text


def test_job_loki_jobspec_is_deleted() -> None:
    assert not (APPS / "services" / "loki.hcl").exists()


def test_volume_no_loki_data_host_volume() -> None:
    assert "loki_data" not in _tf(INFRA)


def test_bucket_no_loki_bucket_or_writer() -> None:
    storage = (APPS / "storage.tf").read_text()
    assert not re.search(r"^\s*loki\s*=\s*\{", storage, re.M)
    assert '"name" = "loki"' not in storage


def test_role_no_loki_seaweedfs_role() -> None:
    services = (INFRA / "services.tf").read_text()
    keyless = re.search(r"seaweedfs_keyless_jobs\s*=\s*\{([^}]*)\}", services)
    assert keyless, "local.seaweedfs_keyless_jobs moved"
    assert not re.search(r"^\s*loki\s*=", keyless.group(1), re.M)


def test_credential_no_loki_seaweedfs_key_in_vault() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    creds = re.search(r'"seaweedfs_credentials"\s*\{\s*for_each\s*=\s*toset\(\[([^\]]*)\]', secrets)
    assert creds, "vault_kv_secret_v2.seaweedfs_credentials moved"
    assert '"loki"' not in creds.group(1)


@pytest.mark.parametrize("root", [INFRA, APPS], ids=["infrastructure", "applications"])
def test_firewall_no_loki_entry_or_ports(root: Path) -> None:
    services = (root / "services.tf").read_text()
    assert not re.search(r"^\s*loki\s*=\s*\{", services, re.M)
    for port in ("3100", "9095"):
        assert not re.search(rf"to any port {port} proto", services), port


def test_alloy_has_no_loki_write() -> None:
    alloy = ALLOY.read_text()
    assert not re.search(r"^\s*loki\.write\s", alloy, re.M)
    assert "loki.write." not in alloy
    assert "192.168.2.47:3100" not in alloy


@pytest.mark.parametrize(
    ("line", "history"),
    [
        ("Loki was removed on 2026-12-11.", True),
        ("Prometheus and Loki were routed until the N1 follow-on.", True),
        ("Alloy ships every line to Loki, which keeps the logs for 30 days and then", False),
        ("Loki stores logs on ubuntu. The Grafana dashboard that read them was removed", False),
    ],
)
def test_mentions_past_tense_must_sit_near_loki(line: str, history: bool) -> None:
    assert bool(PAST_TENSE.search(line)) is history


def _tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", *SCANNED],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return [name for name in out.split("\0") if name and not name.startswith(ALLOWED)]


def _is_kept(name: str, line: str) -> bool:
    return any(name == path and fragment in line for path, fragment in KEPT_LINES)


def test_mentions_of_loki_are_only_history() -> None:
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
            if not LOKI_WORD.search(NOT_THE_SERVICE.sub("", line)):
                continue
            if PAST_TENSE.search(line) or _is_kept(name, line):
                continue
            offenders.append(f"{name}:{number}")
    assert offenders == []
