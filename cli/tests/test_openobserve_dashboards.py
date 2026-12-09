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
from pathlib import Path
from typing import Any

import pytest

from tests.fixtures.promql import metric_names

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
DASHBOARDS = APPS / "openobserve" / "dashboards"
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


# ---- metrics dashboards (eval row r2 of loop ticket openobserve-metrics-dashboards) ----

GRAFANA = REPO_ROOT / "deployments" / "infrastructure" / "services" / "grafana"
PROMETHEUS = REPO_ROOT / "deployments" / "infrastructure" / "services" / "prometheus.hcl"
METRICS_DASHBOARDS = ["cluster-overview", "nomad", "seaweedfs"]


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        pytest.fail(f"{path.relative_to(REPO_ROOT)} does not exist")
    loaded: dict[str, Any] = json.loads(path.read_text())
    return loaded


def _promql_panels(dashboard: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in _panels(dashboard) if p.get("queryType") == "promql"]


def _grafana_metrics_panels(dashboard: dict[str, Any]) -> list[dict[str, Any]]:
    flat = [p for top in dashboard["panels"] for p in [top, *top.get("panels", [])]]
    return [p for p in flat if (p.get("datasource") or {}).get("type") == "prometheus"]


@pytest.mark.parametrize("name", METRICS_DASHBOARDS)
def test_metrics_dashboard_is_v8_with_promql_panels_only(name: str) -> None:
    dashboard = _load(DASHBOARDS / f"{name}.json")
    assert dashboard["version"] == 8
    panels = _panels(dashboard)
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
    for panel in _grafana_metrics_panels(_load(GRAFANA / f"{name}.json")):
        title = panel["title"]
        assert title in titles or f'"{title}"' in ours["description"], (name, title)


@pytest.mark.parametrize("name", METRICS_DASHBOARDS)
def test_metrics_dashboard_writes_metric_names_in_lowercase(name: str) -> None:
    """OpenObserve lowercases names on ingest and PromQL does not
    (spike:openobserve-metrics-dashboards/2)."""
    for panel in _promql_panels(_load(DASHBOARDS / f"{name}.json")):
        for query in panel["queries"]:
            for metric in metric_names(query["query"]):
                assert metric == metric.lower(), (panel["title"], metric)


def _keep_list() -> list[str]:
    text = PROMETHEUS.read_text()
    rule = re.search(
        r"write_relabel_configs:\s*\n\s*-\s*source_labels:\s*\[__name__\]\s*\n"
        r"\s*regex:\s*\"([^\"]+)\"\s*\n\s*action:\s*keep",
        text,
    )
    if not rule:
        pytest.fail("prometheus.hcl has no keep rule on __name__")
    return rule.group(1).split("|")


def test_keep_list_equals_the_metrics_the_dashboards_chart() -> None:
    """A name kept but never charted costs storage. A name charted but not kept
    draws an empty panel."""
    charted = {
        metric
        for path in DASHBOARDS.glob("*.json")
        for panel in _promql_panels(_load(path))
        for query in panel["queries"]
        for metric in metric_names(query["query"])
    }
    kept = [n.lower() for n in _keep_list()]
    assert len(kept) == len(set(kept)), "the keep list names a metric twice"
    assert set(kept) == charted


@pytest.mark.parametrize("name", METRICS_DASHBOARDS)
def test_metrics_dashboard_tables_show_one_row_per_series(name: str) -> None:
    """OpenObserve's "single" mode is a time series picker: one series at a
    time, a row per timestamp. "all" is one row per series, like Grafana's."""
    for panel in _promql_panels(_load(DASHBOARDS / f"{name}.json")):
        if panel["type"] == "table":
            assert panel["config"]["promql_table_mode"] == "all", panel["title"]
            assert panel["config"]["table_aggregations"] == ["last"], panel["title"]
