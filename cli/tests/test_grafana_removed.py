"""Grafana is gone, the alert bot token has a neutral path, and the dash says so.

Eval rows r1 (`-k infrastructure`), r2 (`-k token`) and r3 (`-k dash`) of loop
ticket `grafana-loki-removal`. The operator ordered Grafana removed on
2026-12-11; OpenObserve holds its dashboards and alerts.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"
DASH_TILES = APPS / "services" / "dash" / "tiles.json"
DASH_FRONTEND = REPO_ROOT / "applications" / "dash" / "frontend" / "index.html"

ALERT_BOT_PATH = "default/alerting/telegram"
OLD_ALERT_BOT_PATH = "default/grafana/telegram"


def _tf(root: Path) -> str:
    return "\n".join(path.read_text() for path in sorted(root.glob("*.tf")))


@pytest.mark.parametrize("root", [INFRA, APPS], ids=["infrastructure", "applications"])
def test_infrastructure_no_grafana_resource_in_either_root(root: Path) -> None:
    text = _tf(root)
    assert not re.search(r'^\s*(resource|data|ephemeral)\s+"\w+"\s+"grafana\w*"', text, re.M)
    assert "nomad_job.grafana" not in text
    assert "services/grafana" not in text
    assert not re.search(r"^\s*grafana\s*=\s*\{", text, re.M), "a grafana firewall entry"


def test_infrastructure_grafana_jobspec_and_folder_are_deleted() -> None:
    assert not (INFRA / "services" / "grafana.hcl").exists()
    assert not (INFRA / "services" / "grafana").exists()


def test_infrastructure_oidc_provider_lists_no_grafana_client() -> None:
    oidc = (INFRA / "oidc.tf").read_text()
    assert "vault_identity_oidc_client.grafana" not in oidc
    assert "grafana.lab.orangecluster.nl" not in oidc


def test_infrastructure_edge_has_no_grafana_route() -> None:
    haproxy = (INFRA / "services" / "haproxy.hcl").read_text()
    assert "grafana" not in haproxy.lower()


@pytest.mark.parametrize("name", ["telegram_alert_chat_id", "bifrost_unmonitored_keys"])
def test_infrastructure_drops_the_variables_only_grafana_read(name: str) -> None:
    assert f'variable "{name}"' not in (INFRA / "variables.tf").read_text()
    assert name not in (INFRA / "vars" / "prod.tfvars.example").read_text()


def test_token_both_readers_use_the_neutral_path() -> None:
    services = (APPS / "services.tf").read_text()
    secrets = (APPS / "secrets.tf").read_text()
    assert f'"{ALERT_BOT_PATH}"' in services, "the alert push reads another path"
    ephemeral = re.search(r'ephemeral "vault_kv_secret_v2" "(\w+)" \{([^}]*)\}', secrets)
    assert ephemeral, "the watcher's copy has no ephemeral read"
    assert f'name  = "{ALERT_BOT_PATH}"' in ephemeral.group(2)
    assert f"ephemeral.vault_kv_secret_v2.{ephemeral.group(1)}.data.bot_token" in secrets


def test_token_old_path_is_named_nowhere_in_deployments() -> None:
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in (REPO_ROOT / "deployments").rglob("*")
        if path.is_file()
        and path.suffix in {".tf", ".hcl", ".json", ".example"}
        and OLD_ALERT_BOT_PATH in path.read_text()
    ]
    assert offenders == []


def _tiles() -> list[dict[str, Any]]:
    return [tile for group in json.loads(DASH_TILES.read_text()) for tile in group["tiles"]]


def test_dash_tiles_name_no_grafana() -> None:
    assert "grafana" not in DASH_TILES.read_text().lower()


def test_dash_alerting_tile_watches_openobserve_and_links_to_it() -> None:
    [tile] = [t for t in _tiles() if t["key"] == "alerting"]
    assert [job["name"] for job in tile["jobs"]] == ["openobserve"]
    assert tile["fe"]["url"].startswith("https://openobserve.lab.orangecluster.nl/")


def test_dash_frontend_names_no_grafana() -> None:
    assert "grafana" not in DASH_FRONTEND.read_text().lower()


def test_dash_frontend_tag_moved_past_the_grafana_build() -> None:
    match = re.search(
        r'^\s*dash_frontend_version\s*=\s*"([^"]+)"', (APPS / "services.tf").read_text(), re.M
    )
    assert match
    assert tuple(int(p) for p in match[1].split(".")) > (0, 3, 0)
