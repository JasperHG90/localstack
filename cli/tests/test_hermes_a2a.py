"""Other agents send Hermes tasks over A2A, through agentgateway and nowhere else.

Hermes tells its callers apart only by a token of its own, and shows any of them
everyone's tasks, so agentgateway does both jobs
(spike: .loop/spikes/hermes-a2a-agentgateway/1).
"""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, INFRA, SERVICES, _block, _console

PORT = 9900
TOKENS = {"operator": "$HERMES_A2A_OPERATOR", "ci-job": "$HERMES_A2A_CI_JOB"}


def job() -> str:
    return (SERVICES / "hermes.hcl").read_text()


def gateway(tmp_path: Path) -> dict[str, Any]:
    source = json.dumps(str(SERVICES / "agentgateway" / "gateway.yaml"))
    values = {
        "oidc_issuer": "https://vault.test/provider/lab",
        "token_issuer": "https://vault.test/v1/identity/oidc",
        "ui_redirect_url": "https://gateway.test/oauth/callback",
        "callers": "{}",
        "virtual_keys": "[]",
        "llm_guard": "127.0.0.1:1",
        "hermes_a2a_callers": json.dumps(list(TOKENS)),
        "hermes_a2a_tokens": json.dumps(TOKENS),
        "cluster_maintainer_routes": [],
    }
    loaded: dict[str, Any] = _console(
        tmp_path, "", f"yamldecode(templatefile({source}, {json.dumps(values)}))"
    )
    return loaded


def route(tmp_path: Path) -> dict[str, Any]:
    [found] = [r for r in gateway(tmp_path)["routes"] if r["name"] == "hermes-a2a"]
    assert isinstance(found, dict)
    return found


def test_only_this_node_reaches_hermes_a2a_port(tmp_path: Path) -> None:
    assert re.search(r'A2A_HOST\s+= "127.0.0.1"', job())
    assert re.search(rf'A2A_PORT\s+= "{PORT}"', job())
    assert str(PORT) not in _block((APPS / "services.tf").read_text(), "  firewall_rules = {")
    assert route(tmp_path)["backends"] == [{"host": f"127.0.0.1:{PORT}"}]


def test_a_call_needs_a_token_from_the_same_issuer_as_a_model_call(tmp_path: Path) -> None:
    config = gateway(tmp_path)
    models = config["llm"]["policies"]["jwtAuth"]
    a2a = route(tmp_path)["policies"]["jwtAuth"]
    assert a2a["mode"] == "strict"
    for field in ("issuer", "audiences", "jwks"):
        assert a2a[field] == models[field], field


def test_only_a_granted_caller_gets_in_and_nobody_lists_tasks(tmp_path: Path) -> None:
    """Compared whole: anything added to either rule could let a list through."""
    assert route(tmp_path)["policies"]["authorization"]["rules"] == [
        {"require": f"jwt.gateway_caller in {json.dumps(list(TOKENS))}"},
        {
            "require": '(request.method == "GET" && '
            'request.path.endsWith("/.well-known/agent-card.json")) '
            '|| (request.method == "POST" && json(request.body).method in '
            '["SendMessage", "SendStreamingMessage", "GetTask", "CancelTask", "SubscribeToTask"])'
        },
    ]


def test_the_route_shows_hermes_the_callers_own_token(tmp_path: Path) -> None:
    policies = route(tmp_path)["policies"]
    assert policies["urlRewrite"] == {"path": {"prefix": "/"}}
    assert policies["backendAuth"]["credentials"] == [
        {
            "location": {"header": {"name": "authorization", "prefix": "Bearer "}},
            "expression": f"{json.dumps(TOKENS)}[jwt.gateway_caller]",
        }
    ]


def test_hermes_checks_the_tokens_the_gateway_sends() -> None:
    """With no tokens, Hermes serves anyone on the node without a login."""
    assert (
        '{{- with secret "${a2a_secret}" }}\n'
        "A2A_PEER_TOKENS={{ .Data.data.peer_tokens }}\n"
        "{{- end }}\n"
    ) in job()
    assert 'A2A_TRUSTED_PEERS = "${a2a_callers}"' in job()

    services = (APPS / "services.tf").read_text()
    assert re.search(r"a2a_secret\s+= vault_kv_secret_v2\.hermes_a2a\.path\n", services)
    assert re.search(r'a2a_callers\s+= join\(",", var\.hermes_a2a_callers\)\n', services)
    assert re.search(r"^    all\s+= merge\(.*local\.hermes_a2a_tokens\)$", services, re.M)
    assert 'caller => format("$%s", name)' in services
    assert "path = vault_kv_secret_v2.agentgateway_hermes_a2a.path, field = name" in services

    secrets = (APPS / "secrets.tf").read_text()
    assert '"${caller}:${token.b64_url}"' in _block(
        secrets, 'resource "vault_kv_secret_v2" "hermes_a2a" {'
    )


@pytest.mark.parametrize("callers", [[], ["a.b"], ["a:b"], ["a,b"], ["A"]])
def test_a_caller_list_that_breaks_the_login_is_refused(tmp_path: Path, callers: list[str]) -> None:
    block = _block((APPS / "variables.tf").read_text(), 'variable "hermes_a2a_callers" {')
    changed = block.replace('default     = ["operator"]', f"default     = {json.dumps(callers)}")
    assert changed != block
    (tmp_path / "main.tf").write_text(changed)
    plan = subprocess.run(
        ["terraform", "plan", "-input=false", "-no-color"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert plan.returncode != 0
    assert "Invalid value for variable" in plan.stderr


def test_every_a2a_caller_can_get_a_gateway_token(tmp_path: Path) -> None:
    text = (APPS / "variables.tf").read_text()
    names = ("hermes_a2a_callers", "agentgateway_callers")
    config = "\n".join(_block(text, f'variable "{name}" {{') for name in names)
    loaded = _console(tmp_path, config, "{" + ", ".join(f"{n} = var.{n}" for n in names) + "}")
    assert loaded["hermes_a2a_callers"]
    assert set(loaded["hermes_a2a_callers"]) <= set(loaded["agentgateway_callers"]) - {"hermes"}


def test_each_job_reads_the_tokens_under_its_own_prefix() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    for name, path in {
        "hermes_a2a": "default/hermes/a2a",
        "agentgateway_hermes_a2a": "default/agentgateway/hermes-a2a",
    }.items():
        assert f'"{path}"' in _block(secrets, f'resource "vault_kv_secret_v2" "{name}" {{')


def test_a_caller_gets_fewer_tools_than_a_telegram_chat() -> None:
    """Without an entry, Hermes gives an A2A caller its full default set."""
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    toolsets = yaml.safe_load(text)["platform_toolsets"]
    assert set(toolsets["a2a"]) < set(toolsets["telegram"])
    assert "session_search" not in toolsets["a2a"]


def test_the_card_gives_the_address_callers_use(tmp_path: Path) -> None:
    prefix = route(tmp_path)["matches"][0]["path"]["pathPrefix"]
    services = (APPS / "services.tf").read_text()
    assert f'a2a_public_url = "https://${{local.agentgateway_domain}}{prefix}"' in services


def test_the_edge_waits_longer_than_hermes_does() -> None:
    hermes = re.search(r'A2A_REPLY_TIMEOUT\s+= "(\d+)"', job())
    haproxy = (INFRA / "services" / "haproxy.hcl").read_text()
    edge = re.search(r"^backend agentgateway\n\s+timeout server (\d+)s$", haproxy, re.M)
    assert hermes and edge and int(hermes[1]) < int(edge[1])


def test_hermes_starts_its_a2a_server() -> None:
    """A2A_PORT alone starts it too, so `false` here is the only way to stop it."""
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    assert yaml.safe_load(text)["gateway"]["platforms"]["a2a"]["enabled"] is True
