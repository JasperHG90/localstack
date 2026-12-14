"""OpenObserve dashboards live as JSON in git and a script pushes them on every apply.

Eval row r2 of loop ticket `tempo-to-openobserve`. The API facts the fake below
copies come from spike:tempo-to-openobserve/4 against OpenObserve Enterprise
v1.2.0: POST mints its own dashboard id and titles need not be unique, PUT needs
the current `hash` (500 without, 409 stale), and every PUT changes the hash even
with the same body. So the script finds a dashboard by exact title and PUTs only
when the stored dashboard differs from the file.
"""

import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.fixtures.promql import metric_names

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
DASHBOARDS = APPS / "openobserve" / "dashboards"
ALERTS = APPS / "openobserve" / "alerts"
DASHBOARD = DASHBOARDS / "openviking-traces.json"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_dashboards.sh"

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"
FOLDER = "lab"


def _block(text: str, header: str) -> str:
    """The body of the first block whose opening line matches `header`, by brace depth."""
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


# ---- the dashboard file ----


@pytest.fixture(scope="module")
def dashboard() -> dict[str, Any]:
    if not DASHBOARD.exists():
        pytest.fail(f"{DASHBOARD.relative_to(REPO_ROOT)} does not exist")
    loaded: dict[str, Any] = json.loads(DASHBOARD.read_text())
    return loaded


def _panels(dashboard: dict[str, Any]) -> list[dict[str, Any]]:
    return [panel for tab in dashboard["tabs"] for panel in tab["panels"]]


def _sql(panel: dict[str, Any]) -> str:
    [query] = panel["queries"]
    sql: str = query["query"]
    return sql


def test_dashboard_is_a_v8_dashboard_titled_openviking_traces(dashboard: dict[str, Any]) -> None:
    assert dashboard["version"] == 8
    assert dashboard["title"] == "OpenViking traces"


def test_every_panel_is_custom_sql_on_the_default_traces_stream(
    dashboard: dict[str, Any],
) -> None:
    panels = _panels(dashboard)
    assert len(panels) == 5
    for panel in panels:
        assert panel["queryType"] == "sql", panel["title"]
        [query] = panel["queries"]
        assert query["customQuery"] is True, panel["title"]
        assert query["fields"]["stream"] == "default", panel["title"]
        assert query["fields"]["stream_type"] == "traces", panel["title"]
        assert re.search(r'FROM\s+"default"', query["query"]), panel["title"]


def test_every_alias_the_fields_name_is_selected_by_the_sql(dashboard: dict[str, Any]) -> None:
    """The chart reads columns by alias, so a field the SQL never selects draws nothing."""
    for panel in _panels(dashboard):
        [query] = panel["queries"]
        for axis in ("x", "y", "breakdown"):
            for field in query["fields"][axis]:
                assert f'AS "{field["alias"]}"' in query["query"], (panel["title"], field)


def _panel_where(dashboard: dict[str, Any], condition: str) -> list[str]:
    return [_sql(p) for p in _panels(dashboard) if condition in _sql(p)]


@pytest.mark.parametrize("operation", ["ov_retrieval.fuse_keywords", "ov_retrieval.diversify"])
def test_pass_outcome_panels_count_by_outcome(dashboard: dict[str, Any], operation: str) -> None:
    counts = [
        sql
        for sql in _panel_where(dashboard, f"operation_name = '{operation}'")
        if "count(*)" in sql
    ]
    assert len(counts) == 1, operation
    assert re.search(r'ov_retrieval_outcome AS "breakdown_1"', counts[0])


def test_postgres_panel_is_p95_duration_by_operation(dashboard: dict[str, Any]) -> None:
    [sql] = _panel_where(dashboard, "operation_name LIKE 'ov_postgres.%'")
    assert "approx_percentile_cont(duration, 0.95)" in sql
    assert re.search(r'operation_name AS "breakdown_1"', sql)


@pytest.mark.parametrize(
    ("operation", "column"),
    [
        ("ov_retrieval.fuse_keywords", "ov_retrieval_keyword_hits"),
        ("ov_postgres.search_by_vector", "ov_postgres_rows"),
    ],
)
def test_average_panels_cast_the_string_attribute(
    dashboard: dict[str, Any], operation: str, column: str
) -> None:
    """Integer span attributes arrive as strings: a bare avg() is a 400
    (spike:tempo-to-openobserve/1)."""
    [sql] = [s for s in _panel_where(dashboard, f"operation_name = '{operation}'") if "avg(" in s]
    assert f"avg(CAST({column} AS DOUBLE))" in sql


def test_no_average_reads_an_attribute_without_cast(dashboard: dict[str, Any]) -> None:
    for panel in _panels(dashboard):
        assert not re.search(r"avg\((?!CAST\()", _sql(panel), re.I), panel["title"]


# ---- the apply runs the push ----


def _push_resource() -> str:
    return _block(
        (APPS / "services.tf").read_text(), r'^resource "terraform_data" "openobserve_dashboards"'
    )


def test_push_runs_on_every_apply_and_only_on_timestamp() -> None:
    """OpenObserve keeps dashboards in its own database: a UI edit or a wiped
    volume changes nothing Terraform can see."""
    triggers = re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", _push_resource(), re.M)
    assert triggers == ["timestamp()"]
    assert "input" not in _push_resource()


def test_push_waits_for_the_openobserve_job() -> None:
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _push_resource())
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_push_provisioner_runs_the_script_on_the_dashboards_folder() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_dashboards.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "openobserve/dashboards" in provisioner


# ---- the push script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line. The curl
# stand-in answers like OpenObserve v1.2.0: 401 unless the root login came in
# on stdin, folders and dashboards held in JSON files, ids minted on POST, and
# PUT refused without the current hash.
_STUB = r"""#!__PYTHON__
import json, os, sys, time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

state = Path(os.environ["STUB_STATE"])
name = Path(sys.argv[0]).name
with (state / "argv.jsonl").open("a") as log:
    log.write(json.dumps([name, *sys.argv[1:]]) + "\n")
args = sys.argv[1:]

def save(file, value):
    (state / file).write_text(json.dumps(value))

def load(file):
    return json.loads((state / file).read_text())

def mint():
    n = int((state / "next_id").read_text()) if (state / "next_id").exists() else 1000
    (state / "next_id").write_text(str(n + 1))
    return str(n)

def stored(body, dashboard_id):
    # The server overwrites its own fields and adds some the file never sets.
    return {**body, "dashboardId": dashboard_id, "owner": os.environ["STUB_EMAIL"],
            "created": "2026-12-09T10:00:00Z", "serverOnly": {"added": True}}

if name == "vault":
    fields = {
        "-field=email": os.environ["STUB_EMAIL"],
        "-field=password": os.environ["STUB_PASSWORD"],
    }
    print(next(v for k, v in fields.items() if k in args))
elif name == "curl":
    url = next(a for a in args if a.startswith("http"))
    parts = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    if parts.path == "/healthz":
        calls = state / "healthz_calls"
        n = int(calls.read_text()) + 1 if calls.exists() else 1
        calls.write_text(str(n))
        sys.exit(0 if n >= int(os.environ["STUB_HEALTHY_AFTER"]) else 7)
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
        request = {"method": method, "path": parts.path, "query": query, "body": body}
        log.write(json.dumps(request) + "\n")
    folders = load("folders.json")
    dashboards = load("dashboards.json")
    if parts.path == "/api/v2/default/folders/dashboards":
        if method == "POST":
            if any(f["name"] == body["name"] for f in folders):
                sys.exit(22)
            folders.append({"folderId": mint(), "name": body["name"]})
            save("folders.json", folders)
            print(json.dumps(folders[-1]))
        else:
            print(json.dumps({"list": folders}))
    elif parts.path == "/api/default/dashboards":
        folder = query["folder"]
        if method == "POST":
            new_id = mint()
            dashboards.append({"folder": folder, "hash": mint(), "v8": stored(body, new_id)})
            save("dashboards.json", dashboards)
            print(json.dumps({"v8": dashboards[-1]["v8"], "hash": dashboards[-1]["hash"]}))
        else:
            listed = [{"dashboard_id": d["v8"]["dashboardId"], "title": d["v8"]["title"],
                       "hash": d["hash"], "folder_id": d["folder"], "v8": d["v8"]}
                      for d in dashboards if d["folder"] == folder]
            print(json.dumps({"dashboards": listed}))
    elif parts.path.startswith("/api/default/dashboards/"):
        dashboard_id = parts.path.rsplit("/", 1)[1]
        match = [d for d in dashboards if d["v8"]["dashboardId"] == dashboard_id]
        if not match:
            sys.exit(22)
        current = match[0]
        if method == "PUT":
            if "hash" not in query or query["hash"] != current["hash"]:
                sys.exit(22)
            current["v8"] = stored(body, dashboard_id)
            current["hash"] = mint()
            save("dashboards.json", dashboards)
            print(json.dumps({"v8": current["v8"], "hash": current["hash"]}))
        else:
            print(json.dumps({"v8": current["v8"], "hash": current["hash"], "version": 8}))
    else:
        sys.exit(22)
"""


def _file_dashboard(title: str = "OpenViking traces", sql: str = "SELECT 1") -> dict[str, Any]:
    return {
        "version": 8,
        "dashboardId": "",
        "title": title,
        "description": "",
        "role": "",
        "owner": "",
        "created": "2026-01-01T00:00:00Z",
        "tabs": [
            {
                "tabId": "default",
                "name": "Default",
                "panels": [{"id": "p1", "title": "one", "queries": [{"query": sql}]}],
            }
        ],
    }


def _seeded(file_body: dict[str, Any], folder: str, dashboard_id: str) -> dict[str, Any]:
    v8 = {**file_body, "dashboardId": dashboard_id, "owner": ROOT_EMAIL}
    v8.update(created="2026-12-09T10:00:00Z", serverOnly={"added": True})
    return {"folder": folder, "hash": "777", "v8": v8}


def _run_push(
    tmp_path: Path,
    files: dict[str, dict[str, Any]],
    *,
    folders: list[dict[str, Any]] | None = None,
    dashboards: list[dict[str, Any]] | None = None,
    healthy_after: int = 1,
    extra_env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    bin_dir = tmp_path / "bin"
    state = tmp_path / "state"
    folder_dir = tmp_path / "dashboards"
    for directory in (bin_dir, state, folder_dir):
        directory.mkdir()
    for name, body in files.items():
        (folder_dir / name).write_text(json.dumps(body))
    (state / "folders.json").write_text(json.dumps(folders or []))
    (state / "dashboards.json").write_text(json.dumps(dashboards or []))
    stub = _STUB.replace("__PYTHON__", sys.executable)
    for command in ("vault", "ssh", "curl", "sleep"):
        (bin_dir / command).write_text(stub)
        (bin_dir / command).chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "STUB_STATE": str(state),
        "STUB_EMAIL": ROOT_EMAIL,
        "STUB_PASSWORD": ROOT_PASSWORD,
        "STUB_HEALTHY_AFTER": str(healthy_after),
        **(extra_env or {}),
    }
    result = subprocess.run(
        [
            "bash",
            str(PUSH_SCRIPT),
            "orangepi@192.168.2.29",
            str(tmp_path / "id_rsa"),
            "secret",
            "default/openobserve/root",
            str(folder_dir),
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result, state


def _requests(state: Path, method: str, prefix: str = "/api/default/dashboards") -> list[Any]:
    path = state / "requests.jsonl"
    lines = path.read_text().splitlines() if path.exists() else []
    return [
        r for r in map(json.loads, lines) if r["method"] == method and r["path"].startswith(prefix)
    ]


def _stored(state: Path) -> list[dict[str, Any]]:
    loaded: list[dict[str, Any]] = json.loads((state / "dashboards.json").read_text())
    return loaded


LAB = [{"folderId": "500", "name": FOLDER, "description": FOLDER}]


def test_push_creates_the_folder_and_a_missing_dashboard(tmp_path: Path) -> None:
    result, state = _run_push(tmp_path, {"a.json": _file_dashboard()})
    assert result.returncode == 0, result.stderr
    folders = json.loads((state / "folders.json").read_text())
    assert [f["name"] for f in folders] == [FOLDER]
    [post] = _requests(state, "POST")
    assert post["query"]["folder"] == folders[0]["folderId"]
    assert post["body"]["title"] == "OpenViking traces"
    assert _requests(state, "PUT") == []
    assert len(_stored(state)) == 1


def test_push_reuses_the_folder_by_name(tmp_path: Path) -> None:
    result, state = _run_push(tmp_path, {"a.json": _file_dashboard()}, folders=LAB)
    assert result.returncode == 0, result.stderr
    assert _requests(state, "POST", "/api/v2/") == []
    [post] = _requests(state, "POST")
    assert post["query"]["folder"] == "500"


def test_push_leaves_an_identical_dashboard_alone(tmp_path: Path) -> None:
    """Every PUT changes the hash, so a PUT of the same body is a change."""
    body = _file_dashboard()
    result, state = _run_push(
        tmp_path, {"a.json": body}, folders=LAB, dashboards=[_seeded(body, "500", "42")]
    )
    assert result.returncode == 0, result.stderr
    assert _requests(state, "POST") == []
    assert _requests(state, "PUT") == []
    assert _stored(state)[0]["hash"] == "777"


def test_push_replaces_a_changed_dashboard_with_the_current_hash(tmp_path: Path) -> None:
    edited = _seeded(_file_dashboard(sql="SELECT 'edited in the UI'"), "500", "42")
    result, state = _run_push(
        tmp_path, {"a.json": _file_dashboard()}, folders=LAB, dashboards=[edited]
    )
    assert result.returncode == 0, result.stderr
    assert _requests(state, "POST") == []
    [put] = _requests(state, "PUT")
    assert put["path"] == "/api/default/dashboards/42"
    assert put["query"] == {"folder": "500", "hash": "777"}
    assert put["body"]["dashboardId"] == "42"
    [stored] = _stored(state)
    assert stored["v8"]["tabs"][0]["panels"][0]["queries"][0]["query"] == "SELECT 1"


def test_push_restores_a_panel_added_in_the_ui(tmp_path: Path) -> None:
    edited = _seeded(_file_dashboard(), "500", "42")
    edited["v8"]["tabs"][0]["panels"].append({"id": "p2", "title": "added"})
    result, state = _run_push(
        tmp_path, {"a.json": _file_dashboard()}, folders=LAB, dashboards=[edited]
    )
    assert result.returncode == 0, result.stderr
    assert len(_requests(state, "PUT")) == 1
    assert len(_stored(state)[0]["v8"]["tabs"][0]["panels"]) == 1


def test_push_matches_the_title_exactly(tmp_path: Path) -> None:
    """The list's own title filter is a substring match."""
    other = _seeded(_file_dashboard(title="OpenViking traces (copy)"), "500", "41")
    result, state = _run_push(
        tmp_path, {"a.json": _file_dashboard()}, folders=LAB, dashboards=[other]
    )
    assert result.returncode == 0, result.stderr
    assert len(_requests(state, "POST")) == 1
    assert _requests(state, "PUT") == []


def test_push_fails_when_the_title_matches_more_than_one(tmp_path: Path) -> None:
    body = _file_dashboard(sql="SELECT 2")
    twins = [_seeded(body, "500", "41"), _seeded(body, "500", "42")]
    result, state = _run_push(
        tmp_path, {"a.json": _file_dashboard()}, folders=LAB, dashboards=twins
    )
    assert result.returncode != 0
    assert _requests(state, "POST") == []
    assert _requests(state, "PUT") == []


def test_push_pushes_every_file_in_the_folder(tmp_path: Path) -> None:
    files = {"a.json": _file_dashboard(title="A"), "b.json": _file_dashboard(title="B")}
    result, state = _run_push(tmp_path, files, folders=LAB)
    assert result.returncode == 0, result.stderr
    assert sorted(p["body"]["title"] for p in _requests(state, "POST")) == ["A", "B"]


def test_push_twice_leaves_one_dashboard_and_its_hash(tmp_path: Path) -> None:
    body = _file_dashboard()
    result, state = _run_push(tmp_path, {"a.json": body}, folders=LAB)
    assert result.returncode == 0, result.stderr
    first = _stored(state)
    second_tmp = tmp_path / "again"
    second_tmp.mkdir()
    result, state = _run_push(second_tmp, {"a.json": body}, folders=LAB, dashboards=first)
    assert result.returncode == 0, result.stderr
    assert _stored(state) == first


def test_push_keeps_the_root_password_off_command_lines_and_output(tmp_path: Path) -> None:
    result, state = _run_push(tmp_path, {"a.json": _file_dashboard()})
    assert result.returncode == 0, result.stderr
    argv = (state / "argv.jsonl").read_text()
    assert ROOT_PASSWORD not in argv
    assert ROOT_PASSWORD not in result.stdout
    assert ROOT_PASSWORD not in result.stderr
    assert not re.search(r"^\s*set\s+-\w*x", PUSH_SCRIPT.read_text(), re.M)


def test_push_health_wait_is_bounded(tmp_path: Path) -> None:
    result, state = _run_push(tmp_path, {"a.json": _file_dashboard()}, healthy_after=10_000)
    assert result.returncode != 0
    assert int((state / "healthz_calls").read_text()) <= 120
    assert _requests(state, "POST") == []


def test_push_closes_the_tunnel(tmp_path: Path) -> None:
    result, state = _run_push(tmp_path, {"a.json": _file_dashboard()})
    assert result.returncode == 0, result.stderr
    ssh = [
        call[1:]
        for call in map(json.loads, (state / "argv.jsonl").read_text().splitlines())
        if call[0] == "ssh"
    ]
    assert any("-O" in call and "exit" in call for call in ssh), "the tunnel is left open"


# ---- Bifrost's unmonitored keys (loop ticket openobserve-service-dashboards) ----

PLACEHOLDER = "__BIFROST_UNMONITORED_KEYS__"
UNMONITORED = "secret-key-one|secret-key-two"


def _key_health_dashboard() -> dict[str, Any]:
    return _file_dashboard(
        title="Bifrost", sql=f'bifrost_provider_key_up{{key_name!~"ollama-({PLACEHOLDER})"}}'
    )


def _query_of(dashboard: dict[str, Any]) -> str:
    query: str = dashboard["v8"]["tabs"][0]["panels"][0]["queries"][0]["query"]
    return query


def test_push_fills_in_unmonitored_keys_from_the_environment(tmp_path: Path) -> None:
    result, state = _run_push(
        tmp_path,
        {"bifrost.json": _key_health_dashboard()},
        folders=LAB,
        extra_env={"BIFROST_UNMONITORED_KEYS": UNMONITORED},
    )
    assert result.returncode == 0, result.stderr
    [stored] = _stored(state)
    assert _query_of(stored) == f'bifrost_provider_key_up{{key_name!~"ollama-({UNMONITORED})"}}'


def test_push_inserts_an_ampersand_in_unmonitored_keys_literally(tmp_path: Path) -> None:
    # bash 5.2 turns an unquoted & in ${var//pat/rep} into the matched text.
    keys = "key-a&b|key-c"
    result, state = _run_push(
        tmp_path,
        {"bifrost.json": _key_health_dashboard()},
        folders=LAB,
        extra_env={"BIFROST_UNMONITORED_KEYS": keys},
    )
    assert result.returncode == 0, result.stderr
    [stored] = _stored(state)
    assert _query_of(stored) == f'bifrost_provider_key_up{{key_name!~"ollama-({keys})"}}'


def test_push_compares_the_filled_in_file_so_unmonitored_keys_cause_no_put(
    tmp_path: Path,
) -> None:
    env = {"BIFROST_UNMONITORED_KEYS": UNMONITORED}
    body = _key_health_dashboard()
    result, state = _run_push(tmp_path, {"bifrost.json": body}, folders=LAB, extra_env=env)
    assert result.returncode == 0, result.stderr
    first = _stored(state)
    again = tmp_path / "again"
    again.mkdir()
    result, state = _run_push(
        again, {"bifrost.json": body}, folders=LAB, dashboards=first, extra_env=env
    )
    assert result.returncode == 0, result.stderr
    assert _requests(state, "PUT") == []
    assert _stored(state) == first


def test_push_keeps_unmonitored_keys_off_command_lines_and_output(tmp_path: Path) -> None:
    edited = _seeded(_file_dashboard(title="Bifrost", sql="stale"), "500", "42")
    result, state = _run_push(
        tmp_path,
        {"bifrost.json": _key_health_dashboard()},
        folders=LAB,
        dashboards=[edited],
        extra_env={"BIFROST_UNMONITORED_KEYS": UNMONITORED},
    )
    assert result.returncode == 0, result.stderr
    assert len(_requests(state, "PUT")) == 1
    argv = (state / "argv.jsonl").read_text()
    for key in UNMONITORED.split("|"):
        assert key not in argv
        assert key not in result.stdout
        assert key not in result.stderr


def test_push_refuses_unmonitored_keys_placeholder_without_a_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pushed as is, the regex would match no key and show them all."""
    monkeypatch.delenv("BIFROST_UNMONITORED_KEYS", raising=False)
    result, state = _run_push(tmp_path, {"bifrost.json": _key_health_dashboard()}, folders=LAB)
    assert result.returncode != 0
    assert "BIFROST_UNMONITORED_KEYS" in result.stderr
    assert _requests(state, "POST") == []


def test_unmonitored_keys_variable_is_declared_and_shown_in_the_example() -> None:
    assert re.search(
        r'^variable "bifrost_unmonitored_keys"', (APPS / "variables.tf").read_text(), re.M
    )
    example = (APPS / "vars" / "prod.tfvars.example").read_text()
    assert re.search(r"^bifrost_unmonitored_keys\s*=", example, re.M)


def test_push_provisioner_passes_unmonitored_keys_in_its_environment() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    environment = _block(provisioner, r"^\s*environment\s*=")
    assert re.search(
        r"^\s*BIFROST_UNMONITORED_KEYS\s*=\s*var\.bifrost_unmonitored_keys\s*$", environment, re.M
    )
    command = re.search(r"command\s*=\s*join\(.*?\]\)", provisioner, re.S)
    assert command
    assert "bifrost_unmonitored_keys" not in command.group(0)


def test_bifrost_dashboard_keeps_the_unmonitored_keys_placeholder() -> None:
    """The key names stay out of the public repo: the push fills them in."""
    text = (DASHBOARDS / "bifrost.json").read_text()
    assert PLACEHOLDER in text


# ---- metrics dashboards (eval row r2 of loop ticket openobserve-metrics-dashboards) ----

# Grafana is gone since loop ticket `grafana-loki-removal`; the panel titles it
# provisioned, by datasource, are frozen here.
GRAFANA_PARITY = Path(__file__).resolve().parent / "fixtures" / "grafana_parity.json"
PROMETHEUS = (
    REPO_ROOT / "deployments" / "infrastructure" / "services" / "prometheus" / "prometheus.yml"
)
SERVICE_DASHBOARDS = [
    "bifrost",
    "embark",
    "ingress",
    "nats",
    "node-detail",
    "openviking",
    "postgres",
    "retrieval-quality",
    "services",
]
METRICS_DASHBOARDS = ["cluster-overview", "nomad", "seaweedfs", *SERVICE_DASHBOARDS]
# Service dashboards built after Grafana left, so the parity fixture has no
# entry for them.
NEW_SERVICE_DASHBOARDS = ["omlx"]


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        pytest.fail(f"{path.relative_to(REPO_ROOT)} does not exist")
    loaded: dict[str, Any] = json.loads(path.read_text())
    return loaded


def _promql_panels(dashboard: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in _panels(dashboard) if p.get("queryType") == "promql"]


def _is_log_panel(panel: dict[str, Any]) -> bool:
    return panel.get("queryType") == "sql" and all(
        q["fields"]["stream_type"] == "logs" for q in panel["queries"]
    )


def _grafana_titles(name: str, datasource: str) -> list[str]:
    """Titles of Grafana's `name` dashboard panels that read `datasource`."""
    titles: list[str] = json.loads(GRAFANA_PARITY.read_text())["dashboards"][name][datasource]
    return titles


@pytest.mark.parametrize("name", [*METRICS_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_metrics_dashboard_is_v8_with_promql_panels_besides_its_log_panels(name: str) -> None:
    dashboard = _load(DASHBOARDS / f"{name}.json")
    assert dashboard["version"] == 8
    panels = [p for p in _panels(dashboard) if not _is_log_panel(p)]
    assert panels, name
    for panel in panels:
        assert panel["queryType"] == "promql", panel["title"]
        assert panel["queries"], panel["title"]
        for query in panel["queries"]:
            assert query["customQuery"] is True, panel["title"]
            assert query["fields"]["stream_type"] == "metrics", panel["title"]
            assert query["fields"]["stream"] in metric_names(query["query"]), panel["title"]


@pytest.mark.parametrize("name", METRICS_DASHBOARDS)
def test_metrics_dashboard_has_a_twin_or_a_reason_for_every_grafana_panel(name: str) -> None:
    ours = _load(DASHBOARDS / f"{name}.json")
    titles = {p["title"] for p in _panels(ours)}
    for title in _grafana_titles(name, "prometheus"):
        assert title in titles or f'"{title}"' in ours["description"], (name, title)


@pytest.mark.parametrize("name", [*METRICS_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_metrics_dashboard_writes_metric_names_in_lowercase(name: str) -> None:
    """OpenObserve lowercases names on ingest and PromQL does not
    (spike:openobserve-metrics-dashboards/2)."""
    for panel in _promql_panels(_load(DASHBOARDS / f"{name}.json")):
        for query in panel["queries"]:
            for metric in metric_names(query["query"]):
                assert metric == metric.lower(), (panel["title"], metric)


def _write_relabel_configs() -> list[dict[str, Any]]:
    match = re.search(
        r"^([ \t]*)write_relabel_configs:\n((?:\1[ \t]+\S.*\n)+)", PROMETHEUS.read_text(), re.M
    )
    if not match:
        pytest.fail("prometheus.yml has no write_relabel_configs")
    rules: list[dict[str, Any]] = yaml.safe_load(textwrap.dedent(match.group(2)))
    return rules


def _alternatives(regex: str) -> list[tuple[str, str]]:
    """Split `(a|b);x|(c);y` into (`a|b`, `x`) pairs, refusing anything else."""
    pairs = re.findall(r"\(([^()]*)\);([^|()]+)", regex)
    rebuilt = "|".join(f"({names});{rest}" for names, rest in pairs)
    assert rebuilt == regex, f"the regex is not a list of (names);value alternatives: {regex}"
    return pairs


def _keep_rule() -> dict[str, Any]:
    keeps = [r for r in _write_relabel_configs() if r["action"] == "keep"]
    assert len(keeps) == 1, (
        "two keep rules both apply, so a name scoped by one is lost by the other"
    )
    return keeps[0]


def _scoped_keep() -> dict[str, str]:
    """Each kept name, in Prometheus's case, and the job it is kept for (`.*` for any)."""
    rule = _keep_rule()
    assert rule["source_labels"] == ["__name__", "job"]
    kept: dict[str, str] = {}
    for names, job in _alternatives(rule["regex"]):
        for name in names.split("|"):
            assert name not in kept, f"the keep rule names {name} twice"
            kept[name] = job
    return kept


def _keep_list() -> list[str]:
    return list(_scoped_keep())


def test_scoped_keep_sends_embarks_http_metrics_only_for_embark() -> None:
    """Only Embark's panels chart these, and every Python service exports them
    (spike:openobserve-service-dashboards/1: 1,296 to 42 series for the buckets)."""
    kept = _scoped_keep()
    assert kept["http_requests_total"] == "embark"
    assert kept["http_request_duration_seconds_bucket"] == "embark"


def test_scoped_keep_sends_postgres_metrics_from_one_of_its_two_scrape_jobs() -> None:
    """Jobs postgres and postgres-exporter scrape the same server."""
    pg = {job for name, job in _scoped_keep().items() if name.startswith("pg_")}
    assert pg, "the keep rule keeps no pg_* name"
    assert len(pg) == 1 and pg <= {"postgres", "postgres-exporter"}, pg


def test_scoped_keep_sends_every_other_name_from_any_job() -> None:
    scoped = {"http_requests_total", "http_request_duration_seconds_bucket"}
    for name, job in _scoped_keep().items():
        if name not in scoped and not name.startswith("pg_"):
            assert job == ".*", name


# The le bounds Prometheus held for the two thinned histograms on 2026-12-09.
BIFROST_LE = (
    "0.005 0.01 0.025 0.05 0.1 0.25 0.5 1.0 2.5 5.0 10.0 15.0 30.0 45.0 60.0 90.0 120.0 180.0 "
    "300.0 600.0 900.0 +Inf"
).split()
SEAWEEDFS_LE = (
    "0.0001 0.0002 0.0004 0.0008 0.0016 0.0032 0.0064 0.0128 0.0256 0.0512 0.1024 0.2048 "
    "0.4096 0.8192 1.6384 3.2768 6.5536 13.1072 26.2144 52.4288 104.8576 209.7152 419.4304 "
    "838.8608 +Inf"
).split()
THINNED = {
    "bifrost_upstream_latency_seconds_bucket": (
        BIFROST_LE,
        {"0.1", "0.5", "1.0", "2.5", "5.0", "10.0", "+Inf"},
    ),
    "SeaweedFS_s3_request_seconds_bucket": (
        SEAWEEDFS_LE,
        {"0.1024", "0.4096", "0.8192", "3.2768", "6.5536", "13.1072", "+Inf"},
    ),
}


def _le_drop() -> dict[str, Any]:
    rules = _write_relabel_configs()
    drops = [i for i, r in enumerate(rules) if r["action"] == "drop"]
    assert len(drops) == 1, "there is no single le drop rule"
    keep = next(i for i, r in enumerate(rules) if r["action"] == "keep")
    assert drops[0] > keep, "the le drop runs before the keep"
    rule = rules[drops[0]]
    assert rule["source_labels"] == ["__name__", "le"]
    return rule


def test_le_drop_thins_only_the_bifrost_and_seaweedfs_buckets() -> None:
    regex = _le_drop()["regex"]
    pairs = re.findall(r"([\w:]+);\(([^()]*)\)", regex)
    assert "|".join(f"{name};({bounds})" for name, bounds in pairs) == regex
    assert {name for name, _ in pairs} == set(THINNED)


@pytest.mark.parametrize("name", sorted(THINNED))
def test_le_drop_keeps_inf_and_the_bound_nearest_each_target(name: str) -> None:
    """+Inf and the bounds nearest 0.1, 0.5, 1, 2.5, 5 and 10 s. Without +Inf,
    histogram_quantile has no total and returns nothing."""
    regex = _le_drop()["regex"]
    bounds, expected = THINNED[name]
    kept = {le for le in bounds if not re.fullmatch(regex, f"{name};{le}")}
    assert kept == expected


def test_le_drop_leaves_other_histograms_whole() -> None:
    regex = _le_drop()["regex"]
    for le in BIFROST_LE:
        assert not re.fullmatch(regex, f"http_request_duration_seconds_bucket;{le}"), le


def test_keep_list_equals_the_metrics_dashboards_and_alerts_query() -> None:
    """A name kept but never queried costs storage. A name charted but not kept
    draws an empty panel, and one an alert reads but not kept never fires."""
    charted = {
        metric
        for path in DASHBOARDS.glob("*.json")
        for panel in _promql_panels(_load(path))
        for query in panel["queries"]
        for metric in metric_names(query["query"])
    }
    alerted = {
        metric
        for path in ALERTS.glob("*.json")
        if path.name != "telegram.json"
        for alert in json.loads(path.read_text())
        if alert["query_condition"]["type"] == "promql"
        for metric in metric_names(alert["query_condition"]["promql"])
    }
    assert alerted, "no alert file was read"
    kept = [n.lower() for n in _keep_list()]
    assert len(kept) == len(set(kept)), "the keep list names a metric twice"
    assert set(kept) == charted | alerted


@pytest.mark.parametrize("name", [*METRICS_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_metrics_dashboard_tables_show_one_row_per_series(name: str) -> None:
    """OpenObserve's "single" mode is a time series picker: one series at a
    time, a row per timestamp. "all" is one row per series, like Grafana's."""
    for panel in _promql_panels(_load(DASHBOARDS / f"{name}.json")):
        if panel["type"] == "table":
            assert panel["config"]["promql_table_mode"] == "all", panel["title"]
            assert panel["config"]["table_aggregations"] == ["last"], panel["title"]


# Curated names with no live series on 2026-12-09 (spike:openobserve-service-dashboards/1).
NO_LIVE_SERIES = {
    "bifrost_cost_total",
    "consul_catalog_services",
    "consul_raft_peers",
    "consul_health_node_status",
    "openviking_retrieval_requests_total",
    "openviking_retrieval_zero_result_total",
    "openviking_retrieval_latency_seconds_bucket",
    "openviking_embedding_errors_total",
}
# Nomad emits these only once a restart or an OOM kill happens.
EVENT_ONLY = {"nomad_client_allocs_restart", "nomad_client_allocs_oom_killed"}


def _charted(dashboard: dict[str, Any]) -> set[str]:
    return {
        metric
        for panel in _promql_panels(dashboard)
        for query in panel["queries"]
        for metric in metric_names(query["query"])
    }


@pytest.mark.parametrize("name", [*SERVICE_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_no_panel_charts_a_name_without_live_series(name: str) -> None:
    assert not _charted(_load(DASHBOARDS / f"{name}.json")) & NO_LIVE_SERIES


@pytest.mark.parametrize("name", [*SERVICE_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_event_only_names_without_live_series_are_explained(name: str) -> None:
    dashboard = _load(DASHBOARDS / f"{name}.json")
    if _charted(dashboard) & EVENT_ONLY:
        assert "stay empty until" in dashboard["description"], name


@pytest.mark.parametrize("name", [*SERVICE_DASHBOARDS, *NEW_SERVICE_DASHBOARDS])
def test_service_dashboard_has_no_template_variables(name: str) -> None:
    """Every node, proxy, stream and database is charted instead."""
    variables = _load(DASHBOARDS / f"{name}.json").get("variables") or {}
    assert not variables.get("list"), name


# ---- log dashboards (loop ticket openobserve-log-dashboards) ----

LOG_STREAMS = {"nomad", "journal"}
LOG_DASHBOARDS = sorted([*(n for n in METRICS_DASHBOARDS if n != "seaweedfs"), "logs"])
# OpenObserve's Logs page tails and searches, so the Logs dashboard leaves these out.
UNTRANSLATED_LOG_PANELS = {"Live tail", "Error tail"}
OLD_SENTENCES = ("logs are not in OpenObserve", "come with loop ticket openobserve-log-dashboards")
ALL_DASHBOARDS = sorted(p.stem for p in DASHBOARDS.glob("*.json"))


def _log_panels(dashboard: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in _panels(dashboard) if _is_log_panel(p)]


def _log_queries(name: str) -> list[tuple[str, str]]:
    return [
        (panel["title"], query["query"])
        for panel in _log_panels(_load(DASHBOARDS / f"{name}.json"))
        for query in panel["queries"]
    ]


def test_log_panel_dashboards_are_every_grafana_file_with_a_loki_panel() -> None:
    dashboards = json.loads(GRAFANA_PARITY.read_text())["dashboards"]
    with_loki = sorted(name for name, panels in dashboards.items() if panels["loki"])
    assert with_loki == LOG_DASHBOARDS


@pytest.mark.parametrize("name", LOG_DASHBOARDS)
def test_grafana_log_panel_has_a_sql_twin_on_a_log_stream(name: str) -> None:
    ours = _load(DASHBOARDS / f"{name}.json")
    twins = {p["title"]: p for p in _log_panels(ours)}
    for title in _grafana_titles(name, "loki"):
        if name == "logs" and title in UNTRANSLATED_LOG_PANELS:
            assert title not in twins, title
            assert f'"{title}"' in ours["description"], title
            continue
        assert title in twins, (name, title)
        [query] = twins[title]["queries"]
        assert query["customQuery"] is True, title
        assert query["fields"]["stream"] in LOG_STREAMS, title
        read = set(re.findall(r'FROM\s+"(\w+)"', query["query"]))
        assert read, title
        assert read <= LOG_STREAMS, (title, read)


@pytest.mark.parametrize("title", ["HAProxy / Consul logs", "vault logs"])
def test_log_panel_over_both_sources_reads_both_streams(title: str) -> None:
    [sql] = [s for name in LOG_DASHBOARDS for t, s in _log_queries(name) if t == title]
    assert set(re.findall(r'FROM\s+"(\w+)"', sql)) == LOG_STREAMS
    assert "UNION ALL" in sql


@pytest.mark.parametrize("name", LOG_DASHBOARDS)
def test_log_panel_fields_name_aliases_the_sql_selects(name: str) -> None:
    """The chart reads columns by alias, so a field the SQL never selects draws nothing."""
    for panel in _log_panels(_load(DASHBOARDS / f"{name}.json")):
        [query] = panel["queries"]
        aliases = [f["alias"] for axis in ("x", "y", "breakdown") for f in query["fields"][axis]]
        assert aliases, panel["title"]
        for alias in aliases:
            assert f'AS "{alias}"' in query["query"], (panel["title"], alias)


@pytest.mark.parametrize("name", ALL_DASHBOARDS)
def test_no_description_holds_an_old_sentence(name: str) -> None:
    description = _load(DASHBOARDS / f"{name}.json")["description"]
    for sentence in OLD_SENTENCES:
        assert sentence not in description, (name, sentence)


@pytest.mark.parametrize("name", LOG_DASHBOARDS)
def test_log_dashboard_default_range_is_the_last_hour(name: str) -> None:
    """24 hours of log panels opened at once OOM-killed OpenObserve under 1024 MB
    (spike:openobserve-log-dashboards/4); 1 hour held."""
    duration = _load(DASHBOARDS / f"{name}.json").get("defaultDatetimeDuration")
    assert duration == {
        "type": "relative",
        "relativeTimePeriod": "1h",
        "startTime": None,
        "endTime": None,
    }


LOGQL = re.compile(r'\{\s*\w+\s*(=|=~|!=|!~)\s*"|\|~|\|=|_over_time\(|\brate\(')


@pytest.mark.parametrize("name", ALL_DASHBOARDS)
def test_log_query_has_no_logql_job_filter_or_re_match_word_boundary(name: str) -> None:
    for title, sql in _log_queries(name):
        assert not LOGQL.search(sql), (title, sql)
        assert not re.search(r"\bjob\b", sql), (title, sql)
        assert not re.search(r"re_match\([^)]*\\b", sql), (title, sql)


@pytest.mark.parametrize("name", ALL_DASHBOARDS)
def test_log_query_matches_error_words_with_regexp_like(name: str) -> None:
    """re_match with \\b matches nothing in OpenObserve v1.2.0
    (spike:openobserve-log-dashboards/2)."""
    for title, sql in _log_queries(name):
        if "exception" in sql:
            assert re.search(r"regexp_like\(body, '\(\?i\)\\b\((\w+\|)+\w+\)\\b'\)", sql), title


@pytest.mark.parametrize("name", ALL_DASHBOARDS)
def test_log_query_bounds_a_fixed_window_with_to_timestamp_micros(name: str) -> None:
    """A bare _timestamp compared with now() is HTTP 400
    (spike:openobserve-log-dashboards/2)."""
    for title, sql in _log_queries(name):
        assert not re.search(r"(?<!\()_timestamp\s*[<>]=?\s*now\(\)", sql), title
        if "interval" in sql:
            assert re.search(
                r"to_timestamp_micros\(_timestamp\) >= now\(\) - interval '\d+ (minutes|hour)'",
                sql,
            ), title


def test_logs_json_is_a_v8_dashboard_titled_logs_with_no_template_variables() -> None:
    dashboard = _load(DASHBOARDS / "logs.json")
    assert dashboard["version"] == 8
    assert dashboard["title"] == "Logs"
    assert not (dashboard.get("variables") or {}).get("list")
    panels = _panels(dashboard)
    assert len(panels) == 6
    assert all(_is_log_panel(p) for p in panels)
