"""agentgateway's callers, config and wiring agree across both Terraform roots.

A caller's token is minted from a Vault role in the infrastructure root, and the
models it may use are named in the applications root. The two are applied
separately, so a name in only one of them is a caller the gateway refuses. The
gateway's behavior itself was checked against the real image
(.okf/prototypes/agentgateway-workload-tokens-model-data-and-tool-calls/).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"
SERVICES = APPS / "services"
CALLER_JOBS = ["hermes", "llm-guard", "openobserve", "openviking"]


def _block(text: str, header: str) -> str:
    start = text.find(header)
    if start == -1:
        pytest.fail(f"no `{header}` block")
    depth = 0
    for i in range(text.index("{", start), len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start : i + 1]
    pytest.fail(f"`{header}` block never closes")


def _console(tmp_path: Path, config: str, expression: str) -> Any:
    terraform = shutil.which("terraform")
    if terraform is None:
        pytest.fail("terraform is not on PATH; this test renders the config with it")
    (tmp_path / "main.tf").write_text(config)
    printed = subprocess.run(
        [terraform, "console"],
        input=f"jsonencode({expression})\n",
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(json.loads(printed))


def _variables(tmp_path: Path) -> dict[str, Any]:
    infra, apps = (INFRA / "variables.tf").read_text(), (APPS / "variables.tf").read_text()
    names = {
        "vault_ci_callers": infra,
        "vault_agentgateway_jobs": infra,
        "agentgateway_callers": apps,
        "agentgateway_virtual_keys": apps,
    }
    config = "\n".join(_block(text, f'variable "{name}" {{') for name, text in names.items())
    both = "{" + ", ".join(f"{name} = var.{name}" for name in names) + "}"
    loaded: dict[str, Any] = _console(tmp_path, config, both)
    return loaded


def _gateway(tmp_path: Path, callers: str = "{}", virtual_keys: str = "[]") -> dict[str, Any]:
    source = json.dumps(str(SERVICES / "agentgateway" / "gateway.yaml"))
    values = {
        "oidc_issuer": "https://vault.test/provider/lab",
        "token_issuer": "https://vault.test/v1/identity/oidc",
        "ui_redirect_url": "https://gateway.test/oauth/callback",
        "callers": callers,
        "virtual_keys": virtual_keys,
        "llm_guard": "127.0.0.1:1",
        "hermes_a2a_callers": "[]",
        "hermes_a2a_tokens": "{}",
        "cluster_maintainer_routes": [],
    }
    arguments = "{" + ", ".join(f"{k} = {json.dumps(v)}" for k, v in values.items()) + "}"
    loaded: dict[str, Any] = _console(
        tmp_path, "", f"yamldecode(templatefile({source}, {arguments}))"
    )
    return loaded


# ---- who may call ----


def test_both_roots_name_the_same_callers(tmp_path: Path) -> None:
    variables = _variables(tmp_path)
    ci = {name for name, c in variables["vault_ci_callers"].items() if c["agentgateway"]}
    minted = {*variables["vault_agentgateway_jobs"], *ci, "operator"}
    assert set(variables["agentgateway_callers"]) == minted


def test_every_caller_is_limited_to_known_providers(tmp_path: Path) -> None:
    providers = {"embark", "gemini", "local", "ollama", "typesafe"}
    variables = _variables(tmp_path)
    for name, models in {
        **variables["agentgateway_callers"],
        **variables["agentgateway_virtual_keys"],
    }.items():
        assert models, name
        for model in models:
            provider, slash, _ = model.partition("/")
            assert slash and provider in providers, (name, model)


def test_a_ci_caller_names_its_models(tmp_path: Path) -> None:
    """Anyone who can push a branch to the repository can mint its token."""
    variables = _variables(tmp_path)
    for name, caller in variables["vault_ci_callers"].items():
        if caller["agentgateway"]:
            for model in variables["agentgateway_callers"][name]:
                assert not model.endswith(("/", "*")), (name, model)


# ---- the gateway's config ----


def test_a_call_needs_a_token_or_a_key_the_gateway_accepted(tmp_path: Path) -> None:
    """Both checks are permissive, so without the first rule a call with no
    credential would be served."""
    policies = _gateway(tmp_path)["llm"]["policies"]
    assert policies["jwtAuth"]["mode"] == policies["apiKey"]["mode"] == "permissive"
    assert policies["jwtAuth"]["audiences"] == ["agentgateway"]
    rules = [rule["require"] for rule in policies["authorization"]["rules"]]
    assert rules[0] == "has(jwt.gateway_caller) || has(apiKey.name)"


def test_the_callers_reach_the_model_rule_verbatim(tmp_path: Path) -> None:
    callers = '{"hermes":["ollama/"]}'
    rules = _gateway(tmp_path, callers)["llm"]["policies"]["authorization"]["rules"]
    assert rules[1]["require"].count(callers) == 2


def test_the_model_rule_reads_the_model_the_gateway_will_call(tmp_path: Path) -> None:
    """Some routes name the model in the path, and the gateway takes that one, so
    a rule on the body let a caller name an allowed model and get another. A GET
    with a body reached a provider too. Seen on the real 1.8.1 image."""
    rule = _gateway(tmp_path)["llm"]["policies"]["authorization"]["rules"][1]["require"]
    assert "request.body" not in rule
    assert rule.count("llm.requestModel") == 2
    assert rule.count('request.method == "GET"') == 1
    assert '(request.method == "GET" && request.path == "/v1/models")' in rule


def test_the_admin_port_is_off_and_the_ui_needs_a_login(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    assert gateway["config"]["adminAddr"] == "off"
    assert gateway["ui"]["policies"]["oidc"]["issuer"] == "https://vault.test/provider/lab"
    assert gateway["ui"]["policies"]["authorization"]["rules"]


def test_the_ui_reads_its_logs_from_postgres(tmp_path: Path) -> None:
    """Without a database the Analytics and Logs pages answer with an error."""
    gateway = _gateway(tmp_path)
    assert gateway["config"]["database"] == {"url": "$DATABASE_URL"}
    assert gateway["frontendPolicies"]["accessLog"] == {
        "database": {"add": {"agentgateway.user": "default(jwt.gateway_caller, apiKey.name)"}}
    }, "each caller shows as a user, and no prompt text is stored (no `llm: full`)"


def test_only_the_gateway_task_gets_the_postgres_login() -> None:
    jobspec = (APPS / "services" / "agentgateway.hcl").read_text()
    main, models = jobspec.split('task "models"')
    assert 'role = "${vault_role}"' in main
    assert re.search(
        r'\{\{- with secret "\$\{db_secret\}" \}\}\s*'
        r"DATABASE_URL=postgres://\{\{ \.Data\.username \}\}:\{\{ \.Data\.password \}\}"
        r"@\$\{postgres_host\}:5432/agentgateway\n",
        main,
    )
    assert "db_secret" not in models
    assert "vault_role" not in models

    job = _block((APPS / "services.tf").read_text(), 'resource "nomad_job" "agentgateway" {')
    assert re.search(r'^\s*vault_role\s*=\s*"postgres-agentgateway"', job, re.M)
    assert 'vault_database_secret_backend_role.postgres["agentgateway"].name' in job
    assert "postgresql_database.database" in job.split("depends_on")[1]


def test_no_key_is_written_in_the_config() -> None:
    for name in ("gateway.yaml", "providers.yaml"):
        text = (SERVICES / "agentgateway" / name).read_text()
        for value in re.findall(r"(?:apiKey|clientSecret): (\S+)", text):
            assert value.startswith("$") or value.startswith("\n"), (name, value)


def test_the_sync_script_survives_both_template_passes() -> None:
    """Nomad reads the script inside a jobspec and fills in `${...}` itself."""
    text = (SERVICES / "agentgateway" / "model_sync.py").read_text()
    for marker in ("${", "%{", "{{"):
        assert marker not in text


# ---- the guard on what leaves for a provider ----

# Invented values. Joined from parts so a secret scanner does not stop on them.
RUN = "Aa0Bb1Cc2Dd3Ee4Ff5Gg6Hh7Ii8Jj9Kk0Ll1"
OPENAI_MARK = "T3Blbk" + "FJ"
PEM_KIND = "PRIVATE " + "KEY-----"
INVENTED = {
    "private key": f"-----BEGIN {PEM_KIND}\n{RUN}{RUN}\n{RUN}\n-----END {PEM_KIND}",
    "vault": "hvs." + RUN,
    "github": "ghp_" + RUN,
    "github fine-grained": "github_" + "pat_" + (RUN * 3)[:82],
    "aws id": "AKIA" + "ABCDEFGH234567AB",
    "aws secret": "SECRET_ACCESS_KEY=" + (RUN + "/+Zz")[:40],
    "google": "AIza" + RUN[:35],
    "google since 2026-05": "AQ." + (RUN * 2)[:50],
    "anthropic": "sk-" + "ant-api03-" + RUN,
    "openrouter": "sk-" + "or-v1-" + "0123456789abcdef" * 4,
    "openai": "sk-" + "proj-" + RUN + OPENAI_MARK + RUN,
    "slack": "xoxb" + "-1234567890-" + RUN[:12],
    "slack app": "xapp" + "-1-" + RUN[:20],
    "tailscale": "tskey" + "-auth-" + RUN[:20],
    "telegram": "12345678:AA" + RUN[:33],
    "jwt": ".".join(["eyJ" + RUN[:20], "eyJ" + RUN[:20], RUN]),
    "iban": "NL91 ABNA 0417 1643 00",
    "bsn": "BSN: 123456782",
    "bsn after a tab": "BSN\t123456782",
}
MASKED = "<masked>"


def _guards(tmp_path: Path) -> list[dict[str, Any]]:
    guards: list[dict[str, Any]] = _gateway(tmp_path)["llm"]["policies"]["guardrails"]["request"]
    return guards


def _patterns(tmp_path: Path) -> list[str]:
    return [rule["pattern"] for rule in _guards(tmp_path)[0]["regex"]["rules"]]


def _mask(patterns: list[str], text: str) -> str:
    """The gateway's regex engine is Rust's; re.A gives Python the same classes here."""
    for pattern in patterns:
        text = re.sub(pattern, MASKED, text, flags=re.A)
    return text


def test_one_guard_masks_every_scope_of_every_model(tmp_path: Path) -> None:
    """`reject` would refuse every later call of a session that once held a key,
    and the default scope leaves out tool arguments."""
    gateway = _gateway(tmp_path)
    guard, second = _guards(tmp_path)
    assert set(second) == {"webhook"}, "llm-guard must get the masked text, so it runs second"
    assert guard["regex"]["action"] == "mask"
    assert set(guard["scope"]) == {"systemPrompt", "messages", "toolOutput", "toolInput"}
    assert len(guard["regex"]["rules"]) == 12
    assert not [model["name"] for model in gateway["llm"]["models"] if "guardrails" in model]
    for pattern in _patterns(tmp_path):
        for marker in ("$", "%{", "{{"):
            assert marker not in pattern, "a template pass or the gateway would fill it in"


def test_the_guard_masks_every_listed_secret(tmp_path: Path) -> None:
    """A newline in JSON text is a backslash and an n, so a pattern that starts
    with \\b misses the key after it."""
    patterns = _patterns(tmp_path)
    for name, value in INVENTED.items():
        for before in ("", "x ", "x\n", "x\t", "x\u2013"):
            plain = f"{before}{value}\nafter"
            assert _mask(patterns, plain) == f"{before}{MASKED}\nafter", (name, before)
            encoded = _mask(patterns, json.dumps(plain))
            assert json.loads(encoded) == f"{before}{MASKED}\nafter", (name, before)


def test_masked_arguments_stay_valid_json(tmp_path: Path) -> None:
    """Chat completions and responses carry tool arguments as JSON in a string."""
    patterns = _patterns(tmp_path)
    for name, value in INVENTED.items():
        inner = {"path": "/tmp/x", "text": f"first\n{value}\nlast"}
        arguments = json.dumps({"a": value, "n": 1797521998013124, "nested": json.dumps(inner)})
        masked = json.loads(_mask(patterns, arguments))
        nested = json.loads(masked.pop("nested"))
        assert masked == {"a": MASKED, "n": 1797521998013124}, name
        assert nested == {"path": "/tmp/x", "text": f"first\n{MASKED}\nlast"}, name
    unlabeled = json.dumps({"bsn": "123456782", "SecretAccessKey": RUN + "/+Zz"})
    assert _mask(patterns, unlabeled) == unlabeled, "a match across a quote would break the JSON"


def test_the_guard_leaves_ordinary_text_alone(tmp_path: Path) -> None:
    patterns = _patterns(tmp_path)
    for text in (
        "1797521998013124",
        "2026-12-17T10:00:00.123456Z",
        "d5f07f76ddf50c60f63469e59be5d5d05ebc9f36",
        "image@sha256:" + "ab12" * 16,
        "192.168.2.29:5080",
        "$VAULT_TOKEN",
        "hvs.$TOKEN",
        "AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY",
        "secret_access_key = random_password.seaweedfs_openobserve_secret_key.result",
        "task-or-feature-branch-with-a-very-long-name-here",
        "risk-admin-review-of-the-whole-cluster-2026",
        "disk-ant-farm-simulation-project-files",
        "mask-proj-settings-for-the-long-running-job",
        "the BSN is a nine-digit number",
        "order 123456782",
        "FAQ.md",
    ):
        assert _mask(patterns, text) == text


def test_the_span_says_when_a_call_was_masked(tmp_path: Path) -> None:
    attributes = _gateway(tmp_path)["frontendPolicies"]["tracing"]["attributes"]
    assert attributes["gateway.masked"] == (
        'default(guardrails, []).exists(g, g.action == "mask")'
    ), "true or false on every call"


def test_a_replys_tool_calls_are_parts_of_its_content(tmp_path: Path) -> None:
    """OpenObserve shows a reply's content and no other field."""
    attributes = _gateway(tmp_path)["frontendPolicies"]["tracing"]["attributes"]
    reply = attributes["gen_ai.output.messages"]
    assert '{"type": "tool_call", "id": c.id, "name": c.name, "arguments": c.arguments}' in reply
    assert '"tool_calls"' not in reply


def test_a_decision_call_shows_its_question_and_answers_with_secrets_masked(
    tmp_path: Path,
) -> None:
    """Guardrails skip decision calls, so the span masks with the guard's patterns."""
    attributes = _gateway(tmp_path)["frontendPolicies"]["tracing"]["attributes"]
    asked, answered = attributes["gen_ai.input.messages"], attributes["gen_ai.output.messages"]
    for expression in (asked, answered):
        assert expression.startswith('request.path.endsWith("/systemone") ? ')
    every_pattern = "|".join(f"(?:{pattern})" for pattern in _patterns(tmp_path))
    masking = (
        'toJson({"state": b.state, "questions": b.questions})'
        f'.regexReplaceAll(r"{every_pattern}", "{MASKED}")'
    )
    assert masking in re.sub(r"\n\s*", "", asked), "the span's patterns and the guard's differ"
    assert "json(response.body).answers" in answered


def test_a_decision_reply_comes_back_uncompressed_so_the_span_can_read_it(tmp_path: Path) -> None:
    """Typesafe gzips for a client that accepts it, and the span then has no output."""
    headers = _gateway(tmp_path)["gateways"]["default"]["transformations"]["request"]["set"]
    assert headers["accept-encoding"] == (
        'request.path.endsWith("/systemone") ? "identity" : request.headers["accept-encoding"]'
    )


def test_the_guards_prompt_on_the_span_loses_every_reminder(tmp_path: Path) -> None:
    """regexReplace takes out the first one only; guard.go takes out all."""
    attributes = _gateway(tmp_path)["frontendPolicies"]["tracing"]["attributes"]
    assert '.regexReplaceAll("(?s)<system-reminder>' in attributes["guard.input"]


# ---- the token sidecars ----


def test_the_proxy_listens_on_loopback_only(tmp_path: Path) -> None:
    """It adds the job's token to whatever arrives."""
    source = json.dumps(str(SERVICES / "agentgateway" / "token_proxy.yaml"))
    proxy = _console(
        tmp_path, "", f'yamldecode(templatefile({source}, {{port = 1, gateway = "g:2"}}))'
    )
    assert proxy["gateways"] == {"default": {"port": 1, "bindAddress": "127.0.0.1"}}
    assert set(proxy["config"].values()) == {"off"}
    [route] = proxy["routes"]
    assert "x-api-key" in route["policies"]["requestHeaderModifier"]["remove"]


def test_every_caller_job_has_a_sidecar(tmp_path: Path) -> None:
    assert sorted(_variables(tmp_path)["vault_agentgateway_jobs"]) == CALLER_JOBS


@pytest.mark.parametrize("job", CALLER_JOBS)
def test_the_sidecar_mints_only_its_own_jobs_token(job: str) -> None:
    task = _block((SERVICES / f"{job}.hcl").read_text(), 'task "llm-token-proxy" {')
    assert f'role = "agentgateway-{job}"' in task
    assert re.findall(r'secret "([^"]+)"', task) == [f"identity/oidc/token/agentgateway-{job}"]
    token = task[task.index("identity/oidc/token") :]
    assert re.search(r'destination = "secrets/token"\s+change_mode = "noop"', token)


def test_the_jobs_vault_role_is_bound_to_the_sidecar_task() -> None:
    role = _block(
        (INFRA / "machine_roles.tf").read_text(),
        'resource "vault_jwt_auth_backend_role" "agentgateway_caller" {',
    )
    assert re.search(r'nomad_task\s*=\s*"llm-token-proxy"', role)
    assert "nomad-workloads" not in role


def _proxy_ports() -> str:
    ports = re.search(r"llm_proxy_ports = \{([^}]*)\}", (APPS / "services.tf").read_text())
    assert ports
    return ports[1]


def test_sidecars_on_one_node_use_different_ports() -> None:
    by_job = dict(re.findall(r"([\w-]+)\s*=\s*(\d+)", _proxy_ports()))
    assert sorted(by_job) == CALLER_JOBS
    assert len(set(by_job.values())) == len(by_job)


# ---- the guard ----


def test_the_guard_reports_and_never_stops_a_call(tmp_path: Path) -> None:
    """Both defaults go the other way: reject, and failClosed."""
    guardrails = _gateway(tmp_path)["llm"]["policies"]["guardrails"]
    assert set(guardrails) == {"request"}
    _, guard = guardrails["request"]
    assert guard["webhook"]["action"] == "audit"
    assert guard["webhook"]["failureMode"] == "failOpen"
    assert guard["webhook"]["target"] == {"host": "127.0.0.1:1"}
    assert "x-guard-caller" in guard["webhook"]["headers"]
    assert "traceparent" in guard["webhook"]["headers"]["x-guard-traceparent"]


def test_the_guard_runs_beside_the_gateway_on_loopback() -> None:
    job = (SERVICES / "llm-guard.hcl").read_text()
    assert 'value     = "radxa-dragon-q6a"' in job
    assert '"127.0.0.1:${port}"' in job
    [port] = re.findall(r"llm_guard_port = (\d+)", (APPS / "services.tf").read_text())
    assert port not in re.findall(r"= (\d{4,5})\b", _proxy_ports())


def test_the_guard_may_call_the_model_it_asks(tmp_path: Path) -> None:
    job = _block((APPS / "services.tf").read_text(), 'resource "nomad_job" "llm_guard" {')
    model = re.search(r'model\s*=\s*"([^"]+)"', job)
    assert model
    assert _variables(tmp_path)["agentgateway_callers"]["llm-guard"] == [model[1]]


def test_the_guards_own_calls_do_not_come_back_to_it() -> None:
    """The gateway keeps decision calls out of guardrails, and only those."""
    job = (SERVICES / "llm-guard.hcl").read_text()
    assert re.search(
        r'MODEL_URL\s*=\s*"http://127\.0\.0\.1:\$\{llm_proxy_port\}/v1/systemone"', job
    )
    skipped = re.search(r'SKIP_CALLERS\s*=\s*"([^"]+)"', job)
    assert skipped and {"llm-guard", "openobserve"} <= set(skipped[1].split())


# ---- one address for every caller ----


def _domain() -> str:
    domain = re.search(r'agentgateway_domain = "([^"]+)"', (APPS / "services.tf").read_text())
    assert domain
    return domain[1]


def test_the_sidecars_call_the_gateway_by_name_over_tls(tmp_path: Path) -> None:
    services = (APPS / "services.tf").read_text()
    assert '{ port = port, gateway = "${local.agentgateway_domain}:443" }' in services
    source = json.dumps(str(SERVICES / "agentgateway" / "token_proxy.yaml"))
    proxy = _console(
        tmp_path, "", f'yamldecode(templatefile({source}, {{port = 1, gateway = "g:443"}}))'
    )
    [route] = proxy["routes"]
    assert route["backends"] == [{"host": "g:443"}]
    assert route["policies"]["backendTLS"] == {}, "the certificate must be checked"


def test_only_the_edge_may_dial_the_gateways_port() -> None:
    """A caller that skips the name would send its token over plain HTTP."""
    rules = _block((APPS / "services.tf").read_text(), "    agentgateway = {")
    assert re.findall(r"allow from (\S+) to any port 8090", rules) == ["192.168.2.30"]


def test_the_edge_waits_longer_than_every_retry(tmp_path: Path) -> None:
    policies = _gateway(tmp_path)["llm"]["policies"]
    tries = policies["retry"]["attempts"] + 1
    longest = tries * int(policies["timeout"]["backendRequestTimeout"].removesuffix("s"))
    haproxy = (INFRA / "services" / "haproxy.hcl").read_text()
    edge = re.search(r"^backend agentgateway\n\s+timeout server (\d+)s$", haproxy, re.M)
    assert edge and int(edge[1]) > longest
    assert f"hdr(host) -i {_domain()}\n" in haproxy


def test_bifrost_and_driftwatch_are_gone_from_both_roots() -> None:
    assert not [p for p in SERVICES.iterdir() if p.name.startswith(("bifrost", "driftwatch"))]
    for root in (INFRA, APPS):
        for path in root.glob("*.tf"):
            text = path.read_text()
            assert "bifrost" not in text.lower(), path
            assert 'nomad_job" "driftwatch"' not in text, path
    for name in ("haproxy.hcl", "prometheus/prometheus.yml", "alloy.hcl"):
        text = (INFRA / "services" / name).read_text().lower()
        assert "bifrost" not in text and "driftwatch" not in text, name


def test_the_gateway_reads_every_secret_under_its_own_prefix() -> None:
    """The shared Nomad policy lets a job read `default/<job>/*` and nothing else in KV."""
    services = (APPS / "services.tf").read_text()
    assert 'agentgateway_providers = "${var.secret_mount}/data/default/agentgateway/providers"' in (
        services
    )
    own = (
        "${local.agentgateway_providers}/",
        "${var.secret_mount}/data/default/agentgateway/",
        "vault_kv_secret_v2.agentgateway_",
    )
    for local in ("agentgateway_provider_keys", "agentgateway_client_keys"):
        block = _block(services, f"  {local} = {{")
        paths = re.findall(r'path = "?([^",]+)', block)
        assert len(paths) == block.count("field =") and paths, local
        for path in paths:
            assert path.startswith(own), path
    secrets = (APPS / "secrets.tf").read_text()
    names = re.findall(
        r'resource "vault_kv_secret_v2" "agentgateway_\w+" \{(.*?)\n\}', secrets, re.S
    )
    assert names
    for body in names:
        assert re.search(r'name\s+= "default/agentgateway/', body), body


# ---- literals the two roots share ----


def test_the_edge_and_the_scrape_point_at_the_gateways_node() -> None:
    host = re.search(r'agentgateway_host = "([\d.]+)"', (APPS / "services.tf").read_text())
    assert host
    haproxy = (INFRA / "services" / "haproxy.hcl").read_text()
    assert f"server agentgateway1 {host[1]}:8090 check" in haproxy
    prometheus = (INFRA / "services" / "prometheus" / "prometheus.yml").read_text()
    assert re.search(rf'job_name: agentgateway\n.*\n.*"{re.escape(host[1])}:8091"', prometheus)


def test_the_gateway_runs_on_radxa() -> None:
    jobspec = (SERVICES / "agentgateway.hcl").read_text()
    assert re.findall(r'value\s+= "([\w-]+)"', jobspec) == ["radxa-dragon-q6a"]
    services = (APPS / "services.tf").read_text()
    assert 'agentgateway_host = "192.168.2.50"' in services
    assert 'ssh_user = "radxa"' in _block(services, "    agentgateway = {")
    alerts = json.loads((APPS / "openobserve" / "alerts" / "cluster-health.json").read_text())
    [down] = [a["description"] for a in alerts if a["name"] == "AgentgatewayDown"]
    assert "192.168.2.50" in down and "radxa-dragon-q6a" in down


def test_vault_accepts_the_uis_callback() -> None:
    services = (APPS / "services.tf").read_text()
    assert 'ui_redirect_url = "https://${local.agentgateway_domain}/oauth/callback"' in services
    client = _block(
        (INFRA / "oidc.tf").read_text(), 'resource "vault_identity_oidc_client" "agentgateway" {'
    )
    assert f'"https://{_domain()}/oauth/callback"' in client
