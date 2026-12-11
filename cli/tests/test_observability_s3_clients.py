"""Drift tests: Loki and Tempo log in to SeaweedFS keylessly, and OpenObserve
watches SeaweedFS.

Each client fails quietly when one setting goes missing: without
`AWS_ROLE_ARN`, Tempo's minio-go falls back to anonymous S3 with no error,
and without `RoleArn` and `RoleSessionName`, SeaweedFS refuses loki's
exchange (spike:seaweedfs-workload-identity/3).
"""

import json
import re
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APP_SERVICES = REPO_ROOT / "deployments" / "applications" / "services"
OPENOBSERVE = REPO_ROOT / "deployments" / "applications" / "openobserve"
LOKI = APP_SERVICES / "loki.hcl"
TEMPO = APP_SERVICES / "tempo.hcl"


def _identity(jobspec: str) -> str:
    block = re.search(r"identity \{(.*?)\}", jobspec, re.S)
    if not block:
        pytest.fail("jobspec has no identity block")
    return block.group(1)


@pytest.mark.parametrize("jobspec", [LOKI, TEMPO], ids=["loki", "tempo"])
def test_identity_is_for_seaweedfs(jobspec: Path) -> None:
    identity = _identity(jobspec.read_text())
    assert re.search(r'aud\s*=\s*\["seaweedfs"\]', identity)
    assert 'filepath    = "secrets/nomad_seaweedfs.jwt"' in identity


@pytest.mark.parametrize("jobspec", [LOKI, TEMPO], ids=["loki", "tempo"])
def test_no_hardcoded_old_store_endpoint(jobspec: Path) -> None:
    text = jobspec.read_text()
    assert "192.168.2.29:9000" not in text
    assert "${s3_host}:8333" in text


def test_loki_helper_names_its_role_and_session() -> None:
    text = LOKI.read_text()
    url = re.search(r'"http://\$\{s3_host\}:8333/\?Action=AssumeRoleWithWebIdentity[^"]*"', text)
    assert url, "loki's credential helper does not call SeaweedFS's STS"
    assert "RoleArn=arn:aws:iam::role/loki" in url.group(0)
    assert "RoleSessionName=loki" in url.group(0)
    assert "cat /secrets/nomad_seaweedfs.jwt" in text


def test_tempo_sets_its_role_arn() -> None:
    text = TEMPO.read_text()
    assert re.search(r'AWS_ROLE_ARN\s*=\s*"arn:aws:iam::role/tempo"', text)
    assert re.search(r'AWS_WEB_IDENTITY_TOKEN_FILE\s*=\s*"/secrets/nomad_seaweedfs\.jwt"', text)
    assert re.search(r'TEST_IAM_ENDPOINT\s*=\s*"http://\$\{s3_host\}:8333"', text)


def _cluster_alerts() -> dict[str, str]:
    alerts = json.loads((OPENOBSERVE / "alerts" / "cluster-health.json").read_text())
    return {a["name"]: a["query_condition"]["promql"] for a in alerts}


def test_scrape_job_missing_watches_seaweedfs() -> None:
    query = _cluster_alerts().get("ScrapeJobMissing")
    assert query, "cluster-health.json has no ScrapeJobMissing alert"
    assert 'absent_over_time(up{job="seaweedfs"}' in query


def test_seaweedfs_dashboard_and_alerts_are_provisioned() -> None:
    alerts = _cluster_alerts()
    for name in ("SeaweedFSDown", "SeaweedFSDiskError"):
        assert name in alerts
    assert (OPENOBSERVE / "dashboards" / "seaweedfs.json").exists()
