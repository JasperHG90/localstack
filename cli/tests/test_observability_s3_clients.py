"""Drift tests: OpenObserve watches SeaweedFS.

Registry's keyless SeaweedFS login is pinned in test_registry_s3.py.
"""

import json
from pathlib import Path

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
OPENOBSERVE = REPO_ROOT / "deployments" / "applications" / "openobserve"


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
