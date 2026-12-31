"""OpenObserve's gen_ai agent mapping and model prices live in git and a script pushes them.

Loop ticket `llm-traces-sessions-agents`. The mapping names the span field
OpenObserve reads an agent from at ingest, so each gateway caller shows as
its own agent. The API facts the fake below copies come from
spike:llm-traces-sessions-agents/4 against OpenObserve Enterprise v1.2.0: GET
returns all four keys, empty lists on a fresh org, and PUT replaces all four.

Loop ticket `llm-spans-identity` adds a $0 price for each model that costs
nothing per token, so OpenObserve stops counting their spans as unpriced. The
pricing API facts come from spike:llm-spans-identity/4: GET lists every
definition with its `source`, POST answers 201 and refuses a taken name with
400, and PUT /{id} answers 200.

Loop ticket `openobserve-tool-calls-sql` pushes a scheduled SQL pipeline
from the same script and deletes the realtime pipeline and functions an
earlier ticket pushed; their tests are in test_openobserve_tool_calls.py. The
fake answers the functions and pipelines APIs as OpenObserve v1.2.0 did in
local runs (spike:openobserve-tool-calls-sql/3): GET lists them under `list`,
DELETE of a function a pipeline uses gets 409, POST of a second realtime
pipeline on the same stream gets 400 while scheduled ones may share a name,
and PUT of a pipeline needs its pipeline_id and current version.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
MAPPING = APPS / "openobserve" / "gen_ai" / "agent_mapping.json"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_genai_settings.sh"
MAPPING_API = "/api/default/settings/gen_ai/agent_mapping"
PRICING = APPS / "openobserve" / "gen_ai" / "model_pricing.json"
EMBARK_MODELS = APPS / "services" / "embark" / "models.json"
MODELS_API = "/api/default/llm/models"
TOOL_CALLS_SQL = APPS / "openobserve" / "gen_ai" / "tool_calls.sql"
CROSS_LINKS = APPS / "openobserve" / "cross_links.json"
SETTINGS_API = "/api/default/settings"
TOOL_CALLS_PIPELINE = APPS / "openobserve" / "gen_ai" / "tool_calls_pipeline.json"

# The Ollama Cloud models agentgateway serves on a flat subscription.
OLLAMA_CLOUD_MODELS = {
    "inkling-2-small",
    "gpt-oss:120b",
    "deepseek-v4.1-flash",
    "mistral-large-4",
    "clef:27b",
    "gemma4:31b",
}
MAC_MODELS = {"Qwen4-35B-A3B-3bit", "d1-2B-MLX-4bit"}

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"

FRESH: dict[str, list[str]] = {
    "agent_name_fields": [],
    "agent_id_fields": [],
    "env_fields": [],
    "version_fields": [],
}


def _mapping() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(MAPPING.read_text())
    return loaded


def test_mapping_file_holds_exactly_the_four_keys() -> None:
    assert set(_mapping()) == set(FRESH)


def test_mapping_file_reads_the_agent_from_the_virtual_key_name() -> None:
    mapping = _mapping()
    assert mapping["agent_name_fields"] == ["gateway.caller"]
    assert mapping["agent_id_fields"] == []
    assert mapping["env_fields"] == []
    assert mapping["version_fields"] == []


# ---- the Terraform that runs the push ----


def _block(text: str, header: str) -> str:
    match = re.search(header, text, re.M)
    if not match:
        pytest.fail(f"no block matching {header!r}")
    start = text.index("{", match.start())
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start + 1 : i]
    pytest.fail(f"block {header!r} never closes")


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    runs = [
        m.group(1)
        for m in re.finditer(r'^resource "terraform_data" "(\w+)"', services, re.M)
        if "openobserve_push_genai_settings.sh"
        in _block(services, rf'^resource "terraform_data" "{m.group(1)}"')
    ]
    assert len(runs) == 1, f"terraform_data blocks running the push script: {runs}"
    return _block(services, rf'^resource "terraform_data" "{runs[0]}"')


def test_terraform_push_runs_on_every_apply_and_only_on_timestamp() -> None:
    triggers = re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", _push_resource(), re.M)
    assert triggers == ["timestamp()"]
    assert "input" not in _push_resource()


def test_terraform_push_waits_for_the_openobserve_job() -> None:
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _push_resource())
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_terraform_provisioner_passes_the_root_login_and_the_mapping_file() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_genai_settings.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "openobserve/gen_ai/agent_mapping.json" in provisioner


def test_terraform_provisioner_passes_the_pricing_file() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "openobserve/gen_ai/model_pricing.json" in provisioner


# ---- the pricing file ----


def _pricing() -> dict[str, dict[str, Any]]:
    loaded: dict[str, dict[str, Any]] = json.loads(PRICING.read_text())
    return loaded


def _free() -> dict[str, dict[str, Any]]:
    return {model: d for model, d in _pricing().items() if model != "jev"}


def test_pricing_covers_every_free_model_the_gateway_serves() -> None:
    embark = set(json.loads(EMBARK_MODELS.read_text()))
    assert embark == {"embedding", "reranker"}
    assert set(_free()) == OLLAMA_CLOUD_MODELS | embark | MAC_MODELS


def test_pricing_mac_models_are_free() -> None:
    for model in MAC_MODELS:
        for name in (model, f"local/{model}"):
            matching = [d for d in _pricing().values() if re.search(d["match_pattern"], name)]
            assert len(matching) == 1, name
            assert matching[0]["enabled"] is True, name
            assert matching[0]["tiers"][0]["prices"] == {"input": 0, "output": 0}, name


def test_pricing_one_definition_covers_every_jev_version() -> None:
    versions = ["latest", "preview", "1.13.0", "1.14.0", "1.16.0", "2.0.0"]
    names = [f"{prefix}jev-{version}" for prefix in ("", "typesafe/") for version in versions]
    for name in names:
        matching = [m for m, d in _pricing().items() if re.search(d["match_pattern"], name)]
        assert matching == ["jev"], name
    for name in ("jev", "jev-mini", "jev-1.14.0-mini", "xjev-1.14.0", "a/b/jev-1.14.0"):
        assert not [m for m, d in _pricing().items() if re.search(d["match_pattern"], name)], name


def test_pricing_jev_is_at_list_price() -> None:
    # OpenObserve's prices are per token (spike:price-local-and-jev-models/1).
    assert _pricing()["jev"]["enabled"] is True
    (tier,) = _pricing()["jev"]["tiers"]
    assert tier["prices"]["input"] * 1_000_000 == pytest.approx(0.042)
    assert tier["prices"]["output"] == 0


def test_pricing_patterns_match_the_whole_model_name_with_an_optional_provider() -> None:
    for model, definition in _free().items():
        pattern = re.compile(definition["match_pattern"])
        assert pattern.fullmatch(model), model
        assert pattern.fullmatch(f"ollama/{model}"), model
        for near_miss in (f"{model}-x", f"x{model}", f"a/b/{model}", model[:-1]):
            assert not pattern.search(near_miss), (model, near_miss)


def test_pricing_covers_the_dated_deepseek_tag() -> None:
    pattern = re.compile(_pricing()["deepseek-v4.1-flash"]["match_pattern"])
    assert pattern.search("ollama/deepseek-v4.1-flash:1214")
    assert pattern.search("deepseek-v4.1-flash:1214")


def test_pricing_free_tiers_are_all_zero_and_definitions_are_enabled() -> None:
    names = [d["name"] for d in _pricing().values()]
    assert len(set(names)) == len(names), "POST refuses a taken name"
    for model, definition in _free().items():
        assert definition["enabled"] is True, model
        assert definition["tiers"], model
        for tier in definition["tiers"]:
            assert tier["prices"], model
            assert set(tier["prices"].values()) == {0}, model


# ---- the push script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line. The curl
# stand-in answers like OpenObserve v1.2.0: 401 unless the root login came in
# on stdin, and the mapping stored whole by a PUT and echoed by a GET.
_STUB = r"""#!__PYTHON__
import json, os, sys
from pathlib import Path
from urllib.parse import urlsplit

state = Path(os.environ["STUB_STATE"])
name = Path(sys.argv[0]).name
with (state / "argv.jsonl").open("a") as log:
    log.write(json.dumps([name, *sys.argv[1:]]) + "\n")
args = sys.argv[1:]

if name == "vault":
    fields = {
        "-field=email": os.environ["STUB_EMAIL"],
        "-field=password": os.environ["STUB_PASSWORD"],
    }
    print(next(v for k, v in fields.items() if k in args))
elif name == "curl":
    url = next(a for a in args if a.startswith("http"))
    path = urlsplit(url).path
    if path == "/healthz":
        sys.exit(0)
    config = sys.stdin.read() if "-K" in args else ""
    login = f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"'
    if login not in config:
        sys.exit(22)
    method = args[args.index("-X") + 1] if "-X" in args else "GET"
    body = None
    if "--data" in args:
        data = args[args.index("--data") + 1]
        body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
    with (state / "requests.jsonl").open("a") as log:
        log.write(json.dumps({"method": method, "path": path, "body": body}) + "\n")
    write_out = next(
        (args[i + 1] for i, a in enumerate(args) if a in ("-w", "--write-out")), ""
    )

    def answer(status, reply):
        if status >= 400 and ("-f" in args or "-fsS" in args):
            sys.exit(22)
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.write(write_out.replace("%{http_code}", str(status)))
        sys.exit(0)

    if path == "/api/default/settings/gen_ai/agent_mapping":
        if method == "PUT":
            (state / "mapping.json").write_text(json.dumps(body))
        answer(200, json.loads((state / "mapping.json").read_text()))
    if path == "/api/default/settings":
        settings = json.loads((state / "settings.json").read_text())
        if method == "POST":
            (state / "settings.json").write_text(json.dumps({**settings, **body}))
            answer(200, {"successful": "true"})
        answer(200, {"data": settings})
    functions = json.loads((state / "functions.json").read_text())
    if path == "/api/default/functions":
        if method == "GET":
            answer(200, {"list": functions})
        if method == "POST":
            stored = {**body, "function": body["function"].rstrip(), "numArgs": 1}
            (state / "functions.json").write_text(json.dumps([*functions, stored]))
            answer(200, {"code": 200, "message": "Function saved successfully"})
    pipelines = json.loads((state / "pipelines.json").read_text())
    if path.startswith("/api/default/functions/") and method == "DELETE":
        name = path.rsplit("/", 1)[1]
        if not any(f["name"] == name for f in functions):
            answer(404, {"message": "no such function"})
        users = [p["name"] for p in pipelines for n in p["nodes"]
                 if n["data"]["node_type"] == "function" and n["data"]["name"] == name]
        if users:
            answer(409, {"message": f"Function {name} has pipeline dependencies: {users}"})
        functions = [f for f in functions if f["name"] != name]
        (state / "functions.json").write_text(json.dumps(functions))
        answer(200, {"code": 200, "message": "Function deleted"})

    def as_stored(pipeline, ident, version):
        # A pipeline as GET returns it: server fields added, node data filled in.
        nodes = []
        for node in pipeline["nodes"]:
            data = dict(node["data"])
            if data["node_type"] == "function":
                data.update(num_args=0, raw_fn=None)
            position = {k: float(v) for k, v in node["position"].items()}
            nodes.append({**node, "data": data, "position": position, "is_disabled": False})
        source = {**pipeline["source"], "org_id": "default", "stream_type": "traces"}
        if source["source_type"] == "realtime":
            source["stream_name"] = "default"
        return {**pipeline, "pipeline_id": ident, "version": version, "enabled": True,
                "org": "default", "source": source, "nodes": nodes, "paused_at": None}

    if path == "/api/default/pipelines":
        if method == "GET":
            answer(200, {"list": pipelines})
        known = {f["name"] for f in functions}
        used = {n["data"]["name"] for n in body["nodes"] if n["data"]["node_type"] == "function"}
        if used - known:
            answer(400, {"message": f"function not found: {sorted(used - known)}"})
        if method == "POST":
            realtime = [p for p in pipelines if p["source"]["source_type"] == "realtime"]
            if body["source"]["source_type"] == "realtime" and realtime:
                taken = "A realtime pipeline with same source stream already exists"
                answer(400, {"message": taken})
            stored = as_stored(body, f"pl-{len(pipelines)}", 0)
            (state / "pipelines.json").write_text(json.dumps([*pipelines, stored]))
            answer(200, {"code": 200, "message": "Pipeline created successfully"})
        if method == "PUT":
            ident = body.get("pipeline_id")
            old = next((p for p in pipelines if p["pipeline_id"] == ident), None)
            if old is None:
                answer(404, {"message": f"Pipeline with ID {ident} not found."})
            if body.get("version") != old["version"]:
                answer(400, {"message": "version mismatch"})
            stored = as_stored(body, ident, old["version"] + 1)
            pipelines = [stored if p["pipeline_id"] == ident else p for p in pipelines]
            (state / "pipelines.json").write_text(json.dumps(pipelines))
            answer(200, {"code": 200, "message": "Pipeline updated successfully"})
    if path.startswith("/api/default/pipelines/") and method == "DELETE":
        ident = path.rsplit("/", 1)[1]
        if not any(p["pipeline_id"] == ident for p in pipelines):
            answer(404, {"message": f"Pipeline with ID {ident} not found."})
        pipelines = [p for p in pipelines if p["pipeline_id"] != ident]
        (state / "pipelines.json").write_text(json.dumps(pipelines))
        answer(200, {"code": 200, "message": "Pipeline deleted"})
    models = json.loads((state / "models.json").read_text())
    if path == "/api/default/llm/models":
        if method == "GET":
            answer(200, models)
        if method == "POST":
            if any(m["name"] == body["name"] for m in models):
                answer(400, {"message": "name taken"})
            stored = {**body, "id": f"id-{len(models)}", "source": "org"}
            (state / "models.json").write_text(json.dumps([*models, stored]))
            answer(201, stored)
    if path.startswith("/api/default/llm/models/") and method == "PUT":
        ident = path.rsplit("/", 1)[1]
        if not any(m["id"] == ident for m in models):
            answer(404, {"message": "no such model"})
        stored = {**body, "id": ident, "source": "org"}
        models = [stored if m["id"] == ident else m for m in models]
        (state / "models.json").write_text(json.dumps(models))
        answer(200, stored)
    sys.exit(22)
"""


class _Fake:
    def __init__(self, tmp_path: Path) -> None:
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        for directory in (self.bin, self.state):
            directory.mkdir()
        self.seed(FRESH)
        self.seed_models([])
        self.seed_functions([])
        self.seed_pipelines([])
        self.seed_cross_links([])
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)

    def seed(self, stored: dict[str, Any]) -> None:
        (self.state / "mapping.json").write_text(json.dumps(stored))

    def seed_models(self, stored: list[dict[str, Any]]) -> None:
        (self.state / "models.json").write_text(json.dumps(stored))

    def seed_functions(self, stored: list[dict[str, Any]]) -> None:
        (self.state / "functions.json").write_text(json.dumps(stored))

    def seed_pipelines(self, stored: list[dict[str, Any]]) -> None:
        (self.state / "pipelines.json").write_text(json.dumps(stored))

    def seed_cross_links(self, links: list[dict[str, Any]]) -> None:
        settings = {"scrape_interval": 15, "cross_links": links}
        (self.state / "settings.json").write_text(json.dumps(settings))

    def stored(self, name: str) -> list[dict[str, Any]]:
        loaded: list[dict[str, Any]] = json.loads((self.state / f"{name}.json").read_text())
        return loaded

    def run(self) -> subprocess.CompletedProcess[str]:
        for log in ("requests.jsonl", "argv.jsonl"):
            (self.state / log).unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "STUB_STATE": str(self.state),
            "STUB_EMAIL": ROOT_EMAIL,
            "STUB_PASSWORD": ROOT_PASSWORD,
        }
        return subprocess.run(
            [
                "bash",
                str(PUSH_SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                str(MAPPING),
                str(PRICING),
                str(TOOL_CALLS_SQL),
                str(TOOL_CALLS_PIPELINE),
                str(CROSS_LINKS),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def requests(self, method: str, prefix: str = MAPPING_API) -> list[dict[str, Any]]:
        path = self.state / "requests.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [
            r
            for r in map(json.loads, lines)
            if r["method"] == method and r["path"].startswith(prefix)
        ]


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def test_push_puts_the_whole_file_once_on_a_fresh_org(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert [r["path"] for r in fake.requests("GET")] == [MAPPING_API]
    [put] = fake.requests("PUT")
    assert put["path"] == MAPPING_API
    assert put["body"] == _mapping()


def test_push_puts_the_whole_file_when_the_stored_mapping_is_missing(fake: _Fake) -> None:
    fake.seed({})
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [put] = fake.requests("PUT")
    assert put["body"] == _mapping()


def test_push_puts_the_whole_file_when_one_key_differs(fake: _Fake) -> None:
    fake.seed({**_mapping(), "env_fields": ["deployment.environment"]})
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [put] = fake.requests("PUT")
    assert put["body"] == _mapping()


def test_push_sends_no_put_when_the_stored_mapping_matches(fake: _Fake) -> None:
    fake.seed(dict(reversed(list(_mapping().items()))))
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert fake.requests("GET")
    assert not fake.requests("PUT")


def test_push_keeps_the_root_password_off_command_lines_and_output(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert fake.requests("PUT")
    assert fake.requests("POST", MODELS_API)
    argv = (fake.state / "argv.jsonl").read_text()
    assert ROOT_PASSWORD not in argv
    assert ROOT_PASSWORD not in result.stdout
    assert ROOT_PASSWORD not in result.stderr


# ---- the cross-links push ----


def test_the_trace_link_opens_the_default_stream_from_a_trace_id() -> None:
    [link] = json.loads(CROSS_LINKS.read_text())
    assert link["fields"] == [{"name": "trace_id"}]
    assert "stream=default&trace_id=${field.__value}&" in link["url"]


def test_push_sends_only_the_cross_links_and_only_when_they_differ(fake: _Fake) -> None:
    for posts in (1, 0):
        result = fake.run()
        assert result.returncode == 0, result.stderr
        sent = [r["body"] for r in fake.requests("POST", SETTINGS_API)]
        assert sent == [{"cross_links": json.loads(CROSS_LINKS.read_text())}] * posts


def test_terraform_provisioner_passes_the_cross_links_file() -> None:
    assert "openobserve/cross_links.json" in _block(
        _push_resource(), r'^\s*provisioner "local-exec"'
    )


# ---- the price push ----


def _stored(model: str, ident: str) -> dict[str, Any]:
    """A definition as GET returns it: the file's fields plus the server's, prices as floats."""
    definition = _pricing()[model]
    return {
        **definition,
        "tiers": [
            {**tier, "prices": {k: float(v) for k, v in reversed(tier["prices"].items())}}
            for tier in definition["tiers"]
        ],
        "id": ident,
        "org_id": "default",
        "sort_order": 0,
        "source": "org",
        "created_at": 1796899716,
    }


def _all_stored() -> list[dict[str, Any]]:
    return [_stored(model, f"id-{model}") for model in _pricing()]


def test_pricing_push_runs_when_the_agent_mapping_already_matches(fake: _Fake) -> None:
    fake.seed(_mapping())
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("PUT")
    posts = fake.requests("POST", MODELS_API)
    assert sorted(p["body"]["name"] for p in posts) == sorted(
        d["name"] for d in _pricing().values()
    )


def test_pricing_push_creates_a_missing_definition_and_accepts_201(fake: _Fake) -> None:
    stored = [d for d in _all_stored() if d["id"] != "id-gemma4:31b"]
    fake.seed_models(stored)
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [post] = fake.requests("POST", MODELS_API)
    assert post["path"] == MODELS_API
    assert post["body"] == _pricing()["gemma4:31b"]
    assert not fake.requests("PUT", MODELS_API)


def test_pricing_push_sends_the_jev_price_once(fake: _Fake) -> None:
    def sent() -> list[dict[str, Any]]:
        result = fake.run()
        assert result.returncode == 0, result.stderr
        requests = fake.requests("POST", MODELS_API) + fake.requests("PUT", MODELS_API)
        return [r["body"] for r in requests if r["body"]["name"] == "TypeSafe jev"]

    assert sent() == [_pricing()["jev"]]
    assert sent() == []


def test_pricing_push_updates_a_definition_that_differs(fake: _Fake) -> None:
    stored = _all_stored()
    stored[0]["tiers"] = [{"name": "Default", "prices": {"input": 1e-6, "output": 1e-6}}]
    model = next(iter(_pricing()))
    fake.seed_models(stored)
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [put] = fake.requests("PUT", MODELS_API)
    assert put["path"] == f"{MODELS_API}/id-{model}"
    assert put["body"] == _pricing()[model]
    assert not fake.requests("POST", MODELS_API)


def test_pricing_push_leaves_matching_definitions_alone(fake: _Fake) -> None:
    fake.seed_models(_all_stored())
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert fake.requests("GET", MODELS_API)
    assert not fake.requests("POST", MODELS_API)
    assert not fake.requests("PUT", MODELS_API)
