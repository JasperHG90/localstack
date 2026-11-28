"""While memex's job is commented out, nothing routes, alerts or charts it.

Its old address, 192.168.2.46:8000, now serves embark, so a leftover edge
route or alert points at the wrong service. The staging comment above the
commented-out job lists what to put back.
"""

import re
from pathlib import Path

import pytest

from tests.fixtures.seaweedfs_iam import REPO_ROOT

INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS_SERVICES = REPO_ROOT / "deployments" / "applications" / "services.tf"
GRAFANA = INFRA / "services" / "grafana"


def _uncommented(text: str) -> str:
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def _memex_deployed() -> bool:
    return 'resource "nomad_job" "memex"' in _uncommented(APPS_SERVICES.read_text())


staged = pytest.mark.skipif(_memex_deployed(), reason="memex is deployed")


def test_uncommented_drops_comment_lines_only() -> None:
    assert _uncommented('# resource "nomad_job" "memex" {\nx = 1 # memex') == "\nx = 1 "


@staged
@pytest.mark.parametrize(
    "path",
    [INFRA / "services" / "haproxy.hcl", GRAFANA / "alert-rules.yaml"],
    ids=lambda p: p.name,
)
def test_no_memex_route_or_alert(path: Path) -> None:
    assert "memex" not in _uncommented(path.read_text()).lower()


@staged
@pytest.mark.parametrize(
    "path",
    [GRAFANA / "services.json", GRAFANA / "cluster-overview.json"],
    ids=lambda p: p.name,
)
def test_no_memex_dashboard_panel_or_regex(path: Path) -> None:
    assert "memex" not in path.read_text().lower()


@staged
def test_no_firewall_rule_admits_the_old_memex_host_to_hermes() -> None:
    rule = re.compile(r'"allow from 192\.168\.2\.46 to any port 8642 proto tcp"')
    assert not rule.search(_uncommented(APPS_SERVICES.read_text()))
