"""The cluster maintainer on the RISC-V board: what each program gets and who reaches it.

The board has no Nomad, Vault or Consul, so nothing there corrects a wrong
credential, host list or caller. `just test-sandbox-on` tests the sandbox itself.
"""

import configparser
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, INFRA, REPO_ROOT, SERVICES, _block, _console

APP = REPO_ROOT / "applications" / "cluster-maintainer"
BOOTSTRAP = REPO_ROOT / "bootstrap"
PLAYBOOK = BOOTSTRAP / "playbooks" / "configure_cluster_maintainer.yml"
PROGRAMS = {"diagnostician", "maintainer", "orchestrator"}
CHAT = "ollama/deepseek-v4.1-flash:1214"
GATEWAY = "agentgateway.lab.orangecluster.nl:443"
REPORT_ROUTES = {"hermes-maintainer-report", "hermes-diagnosis-report"}


def compose(*profiles: str) -> dict[str, Any]:
    if not shutil.which("docker"):
        pytest.skip("docker merges the compose files")
    files = [
        f"-f{APP / name}" for name in ("compose.yaml", "compose.live.yaml", "compose.board.yaml")
    ]
    merged = subprocess.run(
        [
            "docker",
            "compose",
            *(f"--profile={p}" for p in profiles),
            *files,
            "config",
            "--format=json",
        ],
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": "/nonexistent"},
    )
    loaded: dict[str, Any] = json.loads(merged.stdout)
    return loaded


def play() -> dict[str, Any]:
    [only] = yaml.safe_load(PLAYBOOK.read_text())
    assert isinstance(only, dict)
    return only


def local(name: str) -> str:
    """One entry of services.tf's locals, up to the next one."""
    found = re.search(
        rf"^  {name}\s+= .*?(?=^  (?:\w+\s+= |#)|^}})",
        (APPS / "services.tf").read_text() + "}",
        re.M | re.S,
    )
    assert found, name
    return found[0]


def variables(*names: str) -> str:
    text = (APPS / "variables.tf").read_text()
    return "\n".join(_block(text, f'variable "{name}" {{') for name in names)


def routes(tmp_path: Path) -> dict[str, dict[str, Any]]:
    """The gateway's routes to the board, rendered the way services.tf does."""
    services = (APPS / "services.tf").read_text()
    argument = re.search(
        r"^ {10}cluster_maintainer_routes = \[\n.*?^ {10}\]\n", services, re.M | re.S
    )
    assert argument
    config = variables("cluster_maintainer_a2a_callers", "agentgateway_callers")
    config += (
        "\nlocals {\n" + local("cluster_maintainer_a2a_names") + local("cluster_maintainer_routes")
    )
    config += argument[0].replace("cluster_maintainer_routes", "rendered", 1) + "}\n"
    source = json.dumps(str(SERVICES / "agentgateway" / "gateway.yaml"))
    values = {
        "oidc_issuer": "https://vault.test/provider/lab",
        "token_issuer": "https://vault.test/v1/identity/oidc",
        "ui_redirect_url": "https://gateway.test/oauth/callback",
        "callers": "{}",
        "virtual_keys": "[]",
        "llm_guard": "127.0.0.1:1",
        "hermes_a2a_callers": '["operator"]',
        "hermes_a2a_tokens": "{}",
    }
    merged = f"merge({json.dumps(values)}, {{cluster_maintainer_routes = local.rendered}})"
    loaded = _console(tmp_path, config, f"yamldecode(templatefile({source}, {merged}))")
    return {route["name"]: route for route in loaded["routes"]}


@pytest.mark.parametrize("profiles", [(), ("maintainer",)])
def test_compose_starts_the_maintainer_only_with_its_profile(profiles: tuple[str, ...]) -> None:
    programs = PROGRAMS if profiles else PROGRAMS - {"maintainer"}
    assert set(compose(*profiles)["services"]) == programs | {f"{p}-proxy" for p in programs}


def test_compose_keeps_every_limit_on_the_board() -> None:
    config = compose("maintainer")
    laptop = yaml.safe_load((APP / "compose.yaml").read_text())["x-limits"]
    for name, service in config["services"].items():
        assert service["read_only"] is True, name
        assert service["cap_drop"] == laptop["cap_drop"] == ["ALL"], name
        assert service["security_opt"] == laptop["security_opt"] == ["no-new-privileges"], name
        assert int(service["mem_limit"]) == 512 * 1024**2, name
        assert service["restart"] == "unless-stopped", name
        assert service["image"].endswith(":riscv64"), name
        assert "ports" not in service, name


def test_compose_leaves_the_agents_no_way_out_but_their_proxy() -> None:
    config = compose("maintainer")
    assert config["networks"]["agents"]["internal"] is True
    for program in PROGRAMS:
        assert list(config["services"][program]["networks"]) == ["agents"]
        assert f"{program}-proxy" in config["services"][program]["depends_on"]
    hosts = {
        program: set(
            config["services"][f"{program}-proxy"]["environment"]["ALLOWED_HOSTS"].split(",")
        )
        for program in PROGRAMS
    }
    assert hosts == {
        "diagnostician": {
            GATEWAY,
            "openobserve.lab.orangecluster.nl:443",
            "nomad.lab.orangecluster.nl:443",
        },
        "maintainer": {GATEWAY, "api.github.com:443", "codeload.github.com:443"},
        "orchestrator": {GATEWAY, "diagnostician:8080", "maintainer:8080"},
    }


def test_compose_uses_the_operators_model_and_files_nothing() -> None:
    services = compose("maintainer")["services"]
    assert {services[p]["environment"]["MODEL"] for p in PROGRAMS} == {CHAT}
    assert services["maintainer"]["environment"]["DRY_RUN"] == "1"


def test_gateway_lets_each_caller_reach_only_its_own_agents(tmp_path: Path) -> None:
    found = routes(tmp_path)
    known = _console(tmp_path, variables("agentgateway_callers"), "keys(var.agentgateway_callers)")
    assert {"hermes", "operator"} < set(known)
    callers = {
        "cluster-maintainer-a2a": sorted(known),
        "cluster-diagnostician-a2a": ["hermes", "openobserve", "operator"],
    }
    # test_maintainer_report.py holds what the reports' routes let through, and
    # test_hermes_github_triage.py what the triage route does.
    assert set(found) == {"hermes-a2a", "hermes-github-triage", *REPORT_ROUTES, *callers}
    for name, allowed in callers.items():
        policies = found[name]["policies"]
        assert policies["jwtAuth"] == found["hermes-a2a"]["policies"]["jwtAuth"]
        assert policies["jwtAuth"]["mode"] == "strict"
        rules = policies["authorization"]["rules"]
        assert rules[0] == {
            "require": f"jwt.gateway_caller in {json.dumps(allowed, separators=(',', ':'))}"
        }
        assert rules[1:] == found["hermes-a2a"]["policies"]["authorization"]["rules"][1:]


def test_openobserve_reaches_the_diagnostician_as_itself(tmp_path: Path) -> None:
    """The diagnostician takes alerts from the caller of this name only, and gives
    it no question (ADR 0077)."""
    policies = routes(tmp_path)["cluster-diagnostician-a2a"]["policies"]
    assert policies["authorization"]["rules"][0] == {
        "require": 'jwt.gateway_caller in ["hermes","openobserve","operator"]'
    }
    [credential] = policies["backendAuth"]["credentials"]
    own = json.loads(re.match(r"\{.*?\}", credential["expression"])[0])  # type: ignore[index]
    assert own["openobserve"] == "$CLUSTER_A2A_DIAGNOSTICIAN_OPENOBSERVE"
    assert list(own.values()).count(own["openobserve"]) == 1
    program = (APP / "internal" / "diagnostician" / "alerts.go").read_text()
    assert 'const alerter = "openobserve"' in program


def test_gateway_shows_another_token_per_caller_and_agent(tmp_path: Path) -> None:
    found = routes(tmp_path)
    tokens: list[str] = []
    for name in ("cluster-maintainer-a2a", "cluster-diagnostician-a2a"):
        [credential] = found[name]["policies"]["backendAuth"]["credentials"]
        assert credential["location"] == {"header": {"name": "authorization", "prefix": "Bearer "}}
        shown, by = re.fullmatch(r"(\{.*?\})(.*)", credential["expression"]).groups()  # type: ignore[union-attr]
        own = json.loads(shown)
        assert all(token.endswith("_" + caller.upper()) for caller, token in own.items())
        tokens += own.values()
        # The expression was tried in the real gateway (spike:message-the-maintainer/1).
        assert (
            by
            == {
                "cluster-maintainer-a2a": ".with(own, jwt.gateway_caller in own ? "
                'own[jwt.gateway_caller] : "$CLUSTER_A2A_ORCHESTRATOR_AGENT")',
                "cluster-diagnostician-a2a": "[jwt.gateway_caller]",
            }[name]
        )
    assert sorted(tokens) == [
        "$CLUSTER_A2A_DIAGNOSTICIAN_HERMES",
        "$CLUSTER_A2A_DIAGNOSTICIAN_OPENOBSERVE",
        "$CLUSTER_A2A_DIAGNOSTICIAN_OPERATOR",
        "$CLUSTER_A2A_ORCHESTRATOR_HERMES",
        "$CLUSTER_A2A_ORCHESTRATOR_OPERATOR",
    ]
    assert "local.cluster_maintainer_a2a_tokens" in local("agentgateway_env")


def test_gateway_and_programs_hold_the_same_token_and_no_two_share_one(tmp_path: Path) -> None:
    secrets = (APPS / "secrets.tf").read_text()
    keys = re.search(
        r"for_each\s+= (.*)", _block(secrets, 'resource "random_id" "cluster_maintainer_a2a" {')
    )
    shown = re.search(
        r"for key, name in .*",
        _block(secrets, 'resource "vault_kv_secret_v2" "agentgateway_cluster_maintainer_a2a" {'),
    )
    program = _block(secrets, 'resource "vault_kv_secret_v2" "cluster_maintainer" {')
    accepted = re.search(r"callers\s+= (.*)", program)
    assert keys and shown and accepted
    config = _block(
        (APPS / "variables.tf").read_text(), 'variable "cluster_maintainer_a2a_callers" {'
    )
    lines = accepted[1].replace("each.value", "callers").replace("each.key", "program")
    config += (
        "\nlocals {\n"
        + local("cluster_maintainer_callers")
        + local("cluster_maintainer_a2a_names")
        + f"  ids = {{ for key in {keys[1]} : key => {{ b64_url = key }} }}\n"
        + f"  gateway = {{ {shown[0]} }}\n"
        + "  programs = { for program, callers in local.cluster_maintainer_callers :\n"
        + f"    program => {lines} }}\n}}\n"
    ).replace("random_id.cluster_maintainer_a2a", "local.ids")
    loaded = _console(tmp_path, config, "{gateway = local.gateway, programs = local.programs}")
    known = [
        (program, *line.split(":"))
        for program, lines in loaded["programs"].items()
        for line in lines.splitlines()
    ]
    tokens = [token for _, _, token in known]
    assert len(tokens) == len(set(tokens)) == 8
    assert loaded["gateway"] == {
        f"CLUSTER_A2A_{program}_{caller}".upper(): token
        for program, caller, token in known
        if caller != "orchestrator"
    }


def test_the_board_drops_the_maintainer_with_its_token() -> None:
    tasks = {t["name"]: t for t in play()["tasks"]}
    stop = tasks["Stop the maintainer when it has no GitHub token"]
    assert stop["when"] == "not maintainer_on"
    services = {
        c.removeprefix("cluster-maintainer-") for c in stop["ansible.builtin.command"]["argv"][3:]
    }
    assert services == {
        f"{name}-1"
        for name in compose("maintainer")["services"].keys() - compose()["services"].keys()
    }
    remove = tasks["Remove the maintainer's credentials when it has no GitHub token"]
    assert remove["when"] == "not maintainer_on"
    assert remove["ansible.builtin.file"] == {
        "path": "/etc/cluster-maintainer/maintainer",
        "state": "absent",
    }


def test_gateway_and_board_agree_on_the_address_and_the_ports(tmp_path: Path) -> None:
    inventory = (BOOTSTRAP / "inventory" / "riscv_board.ini").read_text()
    address = re.search(r"ansible_host=(\S+)", inventory)
    assert address
    services = compose()["services"]
    found = routes(tmp_path)
    for route in play()["vars"]["routes"]:
        service = services[route["program"]]
        assert service["networks"]["agents"]["ipv4_address"] == route["container"]
        path = service["environment"]["PUBLIC_URL"].removeprefix(
            "https://agentgateway.lab.orangecluster.nl"
        )
        gateway = found[path.removeprefix("/a2a/") + "-a2a"]
        assert gateway["matches"] == [{"path": {"pathPrefix": path}}]
        assert gateway["backends"] == [{"host": f"{address[1]}:{route['port']}"}]
    assert play()["vars"]["gateway_node"] in (BOOTSTRAP / "inventory" / "cluster.ini").read_text()


def test_every_gateway_caller_can_get_a_token(tmp_path: Path) -> None:
    names = ("cluster_maintainer_a2a_callers", "agentgateway_callers")
    both = "{" + ", ".join(f"{n} = var.{n}" for n in names) + "}"
    loaded = _console(tmp_path, variables(*names), both)
    for callers in loaded["cluster_maintainer_a2a_callers"].values():
        assert set(callers) - {"agent"} <= set(loaded["agentgateway_callers"])
    # A real caller of that name would be every other one too.
    assert "agent" not in loaded["agentgateway_callers"]


def test_credentials_name_only_the_models_a_program_uses(tmp_path: Path) -> None:
    config = _block((APPS / "variables.tf").read_text(), 'variable "agentgateway_virtual_keys" {')
    keys = _console(tmp_path, config, "var.agentgateway_virtual_keys")
    services = compose("maintainer")["services"]
    for program in PROGRAMS:
        used = {services[program]["environment"].get(name) for name in ("MODEL", "EMBEDDING_MODEL")}
        assert set(keys[f"cluster-{program}"]) == used - {None}, program


def test_credentials_for_openobserve_read_metrics_and_two_log_streams() -> None:
    login = _block(
        (APPS / "secrets.tf").read_text(),
        'resource "terraform_data" "openobserve_cluster_diagnostician_login" {',
    )
    assert re.findall(r'"([\w:]+=Allow\w+)"', login) == [
        "logs:nomad=AllowGet",
        "logs:journal=AllowGet",
        "metrics:_all_default=AllowGet",
    ]


def test_credentials_for_nomad_only_read() -> None:
    roles = (INFRA / "machine_roles.tf").read_text()
    token = _block(roles, 'resource "nomad_acl_token" "cluster_diagnostician" {')
    assert re.search(r'type\s+= "client"', token)
    assert re.search(r"policies\s+= \[nomad_acl_policy\.dash_read\.name\]", token)


def test_credentials_go_to_one_program_each() -> None:
    [sort] = [t for t in play()["tasks"] if t["name"] == "Sort the credentials by program"]
    text = sort["ansible.builtin.set_fact"]["credentials"]
    parts = re.split(r"\{'program': '(\w+)'\}", text)
    owned = dict(zip(parts[1::2], parts[0::2], strict=False))
    assert set(owned) == PROGRAMS
    assert set(re.findall(r"found\.(\w+)", owned["diagnostician"])) == {
        "diagnostician",
        "openobserve",
        "nomad",
    }
    assert set(re.findall(r"found\.(\w+)", owned["orchestrator"])) == {"orchestrator"}
    assert set(re.findall(r"found\.(\w+)", owned["maintainer"])) == {"maintainer", "github"}
    for program, service in ((p, compose("maintainer")["services"][p]) for p in PROGRAMS):
        [secrets] = [v for v in service["volumes"] if v["target"] == "/secrets"]
        assert secrets["source"] == f"/etc/cluster-maintainer/{program}"
        assert secrets["read_only"] is True


def test_the_board_is_outside_the_cluster_inventory() -> None:
    cluster = (BOOTSTRAP / "inventory" / "cluster.ini").read_text()
    board = configparser.ConfigParser(allow_no_value=True, strict=False)
    board.read_string((BOOTSTRAP / "inventory" / "riscv_board.ini").read_text())
    assert board.sections() == ["riscv_board"]
    assert "192.168.2.48" not in cluster
    assert play()["hosts"] == "riscv_board"


def test_the_board_gets_docker_and_no_hashicorp_software() -> None:
    installed = [
        t["ansible.builtin.apt"]["name"] for t in play()["tasks"] if "ansible.builtin.apt" in t
    ]
    assert installed == [["docker.io", "docker-compose-v2"], "prometheus-node-exporter"]


def test_metrics_of_the_board_and_the_agents_are_for_prometheus_only() -> None:
    config = yaml.safe_load(
        re.sub(r"\$\{\w+\}", "x", (INFRA / "services/prometheus/prometheus.yml").read_text())
    )
    scraped = {job["job_name"]: job for job in config["scrape_configs"]}
    targets = {
        job: {
            target: (entry["labels"].get("node") or entry["labels"]["instance"])
            for entry in scraped[job]["static_configs"]
            for target in entry["targets"]
        }
        for job in ("node", "cluster_maintainer")
    }
    assert targets["node"]["192.168.2.48:9100"] == "orange-pi-rv2"
    assert "metrics_path" not in scraped["cluster_maintainer"]
    variables = play()["vars"]
    assert targets["cluster_maintainer"] == {
        f"192.168.2.48:{route['port']}": route["program"] for route in variables["routes"]
    }
    assert re.search(
        rf"ansible_host={variables['prometheus_node']}\b",
        (BOOTSTRAP / "inventory" / "cluster.ini").read_text(),
    )

    written = {
        t["ansible.builtin.copy"]["dest"]: t["ansible.builtin.copy"].get("content", "")
        for t in play()["tasks"]
        if "ansible.builtin.copy" in t
    }
    allowed = {
        dest.rsplit("/", 1)[-1]: re.findall(r"IPAddress(\w+)=(.*)", content)
        for dest, content in written.items()
        if "IPAddress" in content
    }
    assert allowed == {
        "only-prometheus.conf": [("Deny", "any"), ("Allow", "{{ prometheus_node }}")],
        "cluster-maintainer-{{ item.program }}.socket": [
            ("Deny", "any"),
            ("Allow", "{{ gateway_node }} {{ prometheus_node }}"),
        ],
    }
    names = [t["name"] for t in play()["tasks"]]
    assert names.index("Let only Prometheus read the board's metrics") < names.index(
        "Install node_exporter"
    )


def test_gateway_passes_no_request_for_the_metrics(tmp_path: Path) -> None:
    for name in ("cluster-maintainer-a2a", "cluster-diagnostician-a2a"):
        [_, rule] = routes(tmp_path)[name]["policies"]["authorization"]["rules"]
        gets = [part for part in rule["require"].split(" || ") if '"POST"' not in part]
        assert gets == [
            '(request.method == "GET" && request.path.endsWith("/.well-known/agent-card.json"))'
        ]


def test_the_board_is_attacked_before_it_gets_a_credential() -> None:
    names = [t["name"] for t in play()["tasks"]]
    attack = names.index("Build the images, copy them to the board and attack them there")
    assert attack < names.index("Read the credentials from Vault")
    assert attack < names.index("Copy each program its own credentials")


def test_the_board_hides_every_credential_from_the_output() -> None:
    for name in (
        "Read the credentials from Vault",
        "Sort the credentials by program",
        "Copy each program its own credentials",
    ):
        [task] = [t for t in play()["tasks"] if t["name"] == name]
        assert task["no_log"] is True, name
