"""OpenObserve's score configs, scorers, eval jobs and datasets, pushed from git.

Loop ticket `openobserve-evals-from-git`. The files in openobserve/evals/ name
each other and never carry an OpenObserve id; scripts/openobserve_push_evals.sh
looks the names up and sends ids. The fake below copies the API facts the
ticket's spikes found on OpenObserve Enterprise v1.2.0:

- GET lists one row per name at its latest version (spike 3).
- Every PUT bumps the version, even an unchanged one; score configs and scorers
  get a new `id` and keep their `entityId` (spike 4).
- A scorer's GET row is flat: `scorerType`, `template`, `producesScoreConfig*`
  and `params` at the top level, plus derived `referenceBased` and `variables`
  (spikes 4 and 6).
- PUT score_configs refuses `dataType` with 422; scorers are PUT by `entityId`.
- A second POST of a score config or scorer name answers 409; a second POST of
  an eval job name makes a duplicate. PUT keeps a job's status; activating an
  active job answers 400 (spike 3).
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
EVALS = APPS / "openobserve" / "evals"
README = EVALS / "README.md"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_evals.sh"
KINDS = ("score_configs", "scorers", "eval_jobs", "datasets")
FOLDERS = "prompt_folders"
OPERATORS = ["=", "!=", "contains", "not_contains"]

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"
PROVIDERS = [
    {"id": "prov-chat", "name": "agentgateway"},
    {"id": "prov-dec", "name": "agentgateway decisions"},
]


OTHERS = ("guard_", "loop_", "analyst_")


def _files(kind: str) -> list[Path]:
    return sorted((EVALS / kind).glob("*.json"))


def _load(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text())
    return loaded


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


# ---- the files ----


def _guard(kind: str) -> dict[str, dict[str, Any]]:
    return {f.stem: _load(f) for f in _files(kind) if f.stem.startswith("guard_")}


def test_files_hold_one_of_each_kind_for_viking_search() -> None:
    names = {
        kind: [_load(f)["name"] for f in _files(kind) if not f.stem.startswith(OTHERS)]
        for kind in KINDS
    }
    assert names == {
        "score_configs": ["viking_search_hit"],
        "scorers": ["viking_search_hit"],
        "eval_jobs": ["[TEST] viking_search relevance"],
        "datasets": ["viking_search_calls"],
    }


def test_guard_scores_every_question_on_the_mac_so_no_text_leaves_the_house() -> None:
    scorers = _guard("scorers")
    assert len(scorers) == 13
    assert set(scorers) == set(_guard("score_configs"))
    for stem, scorer in scorers.items():
        assert scorer["params"]["model"] == "local/d1-2B-MLX-4bit"
        assert scorer["scoreConfig"] == stem
    used = {s["name"] for job in _guard("eval_jobs").values() for s in job["scorers"]}
    assert used == set(scorers)


def test_guard_leaves_out_openobserves_own_judges() -> None:
    for job in _guard("eval_jobs").values():
        conditions = job["filterCondition"]["conditions"]
        assert conditions["logicalOperator"] == "AND"
        pairs = {(c["column"], c["operator"], c["value"]) for c in conditions["conditions"]}
        assert ("gateway_caller", "!=", "openobserve") in pairs


def test_guard_scores_only_the_fields_the_gateway_cuts_to_one_message() -> None:
    gateway = (APPS / "services" / "agentgateway" / "gateway.yaml").read_text()
    jobs = _guard("eval_jobs")
    assert set(jobs) == {"guard_input", "guard_output"}
    assert all(job["paused"] is True for job in jobs.values()), "llm-guard took over"
    for field, job in jobs.items():
        mappings = [scorer["inputMapping"] for scorer in job["scorers"]]
        assert mappings == [{"input": f"{{{{{field}}}}}"}] * len(mappings)
        [label] = [
            c["value"]
            for c in job["filterCondition"]["conditions"]["conditions"]
            if c["column"] == field
        ]
        attribute = re.search(
            rf"^      {field.replace('_', '.')}: \|\n((?:        .*\n)+)", gateway, re.M
        )
        assert attribute and f'"{label}\\n\\n"' in attribute[1]
        assert "text.substring(0, 8000)" in attribute[1]
    prompt = re.search(r"^      guard\.input: \|\n((?:        .*\n)+)", gateway, re.M)
    assert prompt
    for rule in (
        "all[size(all) - 1]",
        'm.role != "user" ? ""',
        "has(b.messages) ? b.messages",
        '!(m.role in ["system", "developer"])',
        "<system-reminder>.*?</system-reminder>",
    ):
        assert rule in prompt[1], rule
    assert "messages.map" not in prompt[1] and "messages.filter" not in prompt[1]


def test_guard_asks_what_the_prototype_measured() -> None:
    measured = json.loads(
        (
            REPO_ROOT
            / ".okf"
            / "prototypes"
            / "content-moderation-with-a-decision-model"
            / "questions.json"
        ).read_text()
    )["questions"]
    jobs = _guard("eval_jobs")
    for question in measured:
        name = f"guard_{question['name']}"
        template = (EVALS / "scorers" / f"{name}.txt").read_text()
        expected = "\n".join(
            ["{{input}}", "", question["instructions"], *question.get("criteria", {}).values()]
        )
        assert template == expected + "\n", name
        assert f"Over {question['threshold']}" in _guard("score_configs")[name]["description"]
        for side in ("input", "output"):
            used = {s["name"] for s in jobs[f"guard_{side}"]["scorers"]}
            assert (name in used) == (side in question["apply_to"]), (name, side)


def test_files_reference_each_other_by_name() -> None:
    configs = {_load(f)["name"] for f in _files("score_configs")}
    scorers = {_load(f)["name"] for f in _files("scorers")}
    for path in _files("scorers"):
        scorer = _load(path)
        assert scorer["scoreConfig"] in configs
        assert scorer["provider"] in {p["name"] for p in PROVIDERS}
        assert (path.parent / scorer["templateFile"]).is_file()
    for path in _files("eval_jobs"):
        for entry in _load(path)["scorers"]:
            assert entry["name"] in scorers


def test_files_carry_no_openobserve_id() -> None:
    for kind in KINDS:
        for path in [*_files(kind), *(EVALS / kind).glob("*.txt")]:
            text = path.read_text()
            assert not re.search(r"\d{15,}", text), f"{path} holds what looks like an id"
            if path.suffix == ".json":
                keys = set(_load(path))
                assert not keys & {"id", "entityId", "provider_id", "producesScoreConfigId"}


def test_files_job_samples_ten_percent_of_viking_search_calls_with_clef() -> None:
    job = _load(EVALS / "eval_jobs" / "viking_search_relevance.json")
    assert (job["samplingMode"], job["samplingValue"]) == ("rate", 0.1)
    conditions = job["filterCondition"]["conditions"]["conditions"]
    pairs = {(c["column"], c["operator"], c["value"]) for c in conditions}
    assert ("gen_ai_tool_name", "=", "viking_search") in pairs
    assert ("gen_ai_operation_name", "=", "execute_tool") in pairs
    scorer = _load(EVALS / "scorers" / "viking_search_hit.json")
    assert scorer["provider"] == "agentgateway decisions"


def test_guard_dashboard_uses_the_thresholds_the_score_configs_state() -> None:
    path = APPS / "openobserve" / "dashboards" / "llm-guard-shadow.json"
    queries = [p["queries"][0]["query"] for p in _load(path)["tabs"][0]["panels"]]
    hits = [q for q in queries if "value_numeric >=" in q]
    assert len(hits) == 3
    for query in hits:
        assert "WHEN name = 'guard_sexual_minors' THEN 0.2 ELSE 0.5" in query
    for stem, config in _guard("score_configs").items():
        threshold = "0.2" if stem == "guard_sexual_minors" else "0.5"
        assert (
            f"Over {threshold}" in config["description"]
            or f"over {threshold}" in config["description"].lower()
        )


# ---- the Terraform that runs the push ----


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    runs = [
        m.group(1)
        for m in re.finditer(r'^resource "terraform_data" "(\w+)"', services, re.M)
        if "openobserve_push_evals.sh"
        in _block(services, rf'^resource "terraform_data" "{m.group(1)}"')
    ]
    assert runs == ["openobserve_evals"]
    return _block(services, r'^resource "terraform_data" "openobserve_evals"')


def test_terraform_push_runs_on_every_apply_after_the_providers() -> None:
    resource = _push_resource()
    assert re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", resource, re.M) == ["timestamp()"]
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", resource)
    assert depends
    names = {d.strip() for d in depends.group(1).split(",")}
    assert {"nomad_job.openobserve", "terraform_data.openobserve_providers"} <= names


def test_terraform_provisioner_passes_root_login_and_evals_folder() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_evals.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert '"${abspath(path.module)}/openobserve/evals"' in provisioner


# ---- the README ----


def test_readme_documents_every_kind_key_and_operator() -> None:
    text = README.read_text()
    for kind in (*KINDS, FOLDERS):
        assert f"`{kind}/`" in text, kind
    for operator in OPERATORS:
        assert f"`{operator}`" in text, operator
    for kind in (*KINDS, FOLDERS):
        for path in _files(kind):
            for key in _load(path):
                assert f"`{key}`" in text, f"{kind} key {key}"
    assert "scripts/openobserve_push_evals.sh" in text
    assert re.search(r"paused", text, re.I)


def test_readme_operator_list_matches_the_script() -> None:
    script = PUSH_SCRIPT.read_text()
    match = re.search(r"^operators='(\[.*\])'$", script, re.M)
    assert match
    assert json.loads(match.group(1)) == OPERATORS


# ---- the push script, against a fake OpenObserve ----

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
    sys.exit(0)
if name != "curl":
    sys.exit(0)

url = next(a for a in args if a.startswith("http"))
path = urlsplit(url).path
if path == "/healthz":
    sys.exit(0)
config = sys.stdin.read() if "-K" in args else ""
if f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"' not in config:
    sys.exit(22)
method = args[args.index("-X") + 1] if "-X" in args else "GET"
body = None
if "--data" in args:
    data = args[args.index("--data") + 1]
    body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
with (state / "requests.jsonl").open("a") as log:
    log.write(json.dumps({"method": method, "path": path, "body": body}) + "\n")

db = json.loads((state / "db.json").read_text())


def save():
    (state / "db.json").write_text(json.dumps(db))


def answer(reply):
    sys.stdout.write(json.dumps(reply) + "\n")
    sys.exit(0)


def new_id():
    db["seq"] += 1
    return str(7000000000000000000 + db["seq"])


def scorer_row(b, entity, version):
    s = b["scorer"]
    return {"id": new_id(), "entityId": entity, "orgId": "default", "version": version,
            "name": b["name"], "description": b.get("description"), "scorerType": s["type"],
            "template": s["template"], "producesScoreConfigId": s["producesScoreConfigId"],
            "producesScoreConfigVersion": s["producesScoreConfigVersion"], "params": s["params"],
            "variables": ["input", "output"], "referenceBased": False, "outputSchema": None,
            "isActive": True, "createdAt": 1, "updatedAt": 2}


if path == "/api/v2/default/folders/prompts":
    if method == "POST":
        db["prompt_folders"].append({"folderId": new_id(), **body})
        save()
    answer({"list": db["prompt_folders"]})
parts = path.split("/")[3:]
kind = parts[0]
rows = db.get(kind, [])
if method == "GET" and len(parts) == 1:
    answer({"list": rows})
if method == "POST" and len(parts) == 1:
    if kind in ("score_configs", "scorers") and any(r["name"] == body["name"] for r in rows):
        sys.exit(22)
    if kind == "score_configs":
        row = {"id": new_id(), "entityId": new_id(), "orgId": "default", "version": 1, **body,
               "categories": None, "healthyThreshold": None, "isActive": True}
    elif kind == "scorers":
        row = scorer_row(body, new_id(), 1)
    elif kind == "eval_jobs":
        row = {"id": new_id(), "orgId": "default", **body, "status": "draft", "version": 1,
               "pipelineId": None, "health": None}
    else:
        row = {"id": new_id(), "orgId": "default", **body, "globalVersion": 0, "itemCount": 0}
    db[kind] = rows + [row]
    save()
    answer(row)
if method == "PUT" and len(parts) == 2:
    key = "entityId" if kind in ("score_configs", "scorers") else "id"
    [old] = [r for r in rows if r[key] == parts[1]] or [None]
    if old is None:
        sys.exit(22)
    if kind == "score_configs":
        if "dataType" in body:
            sys.exit(22)
        row = {**old, **body, "id": new_id(), "version": old["version"] + 1}
    elif kind == "scorers":
        row = scorer_row(body, old["entityId"], old["version"] + 1)
    elif kind == "eval_jobs":
        row = {**old, **body, "version": old["version"] + 1}
    else:
        row = {**old, **body}
    db[kind] = [row if r is old else r for r in rows]
    save()
    answer(row)
if method == "POST" and len(parts) == 3 and parts[2] == "activate":
    [job] = [r for r in rows if r["id"] == parts[1]]
    if job["status"] == "active":
        sys.exit(22)
    job["status"] = "active"
    save()
    answer(job)
if method == "POST" and len(parts) == 3 and parts[2] == "pause":
    [job] = [r for r in rows if r["id"] == parts[1]]
    if job["status"] != "active":
        sys.exit(22)
    job["status"] = "paused"
    save()
    answer(job)
sys.exit(22)
"""


def _viking_only(target: Path) -> Path:
    """One file of each kind, so a test can follow a single object."""
    shutil.copytree(EVALS, target, ignore=shutil.ignore_patterns(*(f"{o}*" for o in OTHERS)))
    return target


class _Fake:
    def __init__(self, tmp_path: Path) -> None:
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        for directory in (self.bin, self.state):
            directory.mkdir()
        self.evals = _viking_only(tmp_path / "viking")
        self.seed({})
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)
        assert shutil.which("jq"), "the push script needs jq"

    def seed(self, stored: dict[str, list[dict[str, Any]]]) -> None:
        db = {
            "seq": 0,
            "providers": PROVIDERS,
            **{k: [] for k in (*KINDS, FOLDERS)},
            **stored,
        }
        (self.state / "db.json").write_text(json.dumps(db))

    def db(self) -> dict[str, Any]:
        loaded: dict[str, Any] = json.loads((self.state / "db.json").read_text())
        return loaded

    def run(self, evals: Path | None = None) -> subprocess.CompletedProcess[str]:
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
                str(evals or self.evals),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def writes(self) -> list[dict[str, Any]]:
        path = self.state / "requests.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [r for r in map(json.loads, lines) if r["method"] != "GET"]


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def _ok(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode == 0, result.stderr


def test_push_creates_every_object_with_ids_resolved_and_activates_the_job(fake: _Fake) -> None:
    _ok(fake.run())
    db = fake.db()
    [config] = db["score_configs"]
    [scorer] = db["scorers"]
    [job] = db["eval_jobs"]
    [dataset] = db["datasets"]
    assert scorer["producesScoreConfigId"] == config["entityId"]
    assert scorer["producesScoreConfigVersion"] == config["version"]
    assert scorer["params"]["provider_id"] == "prov-dec"
    template = (EVALS / "scorers" / "viking_search_hit.txt").read_text()
    assert scorer["template"] == template
    assert job["scorers"] == [scorer["entityId"]]
    assert list(job["inputMapping"]) == [scorer["entityId"]]
    assert job["status"] == "active"
    assert dataset["name"] == "viking_search_calls"


def test_push_creates_every_file_in_the_folder_once(fake: _Fake) -> None:
    _ok(fake.run(EVALS))
    assert {k: len(fake.db()[k]) for k in KINDS} == {k: len(_files(k)) for k in KINDS}
    _ok(fake.run(EVALS))
    assert fake.writes() == []


def test_push_makes_the_analysts_place_once_and_leaves_its_objects_alone(fake: _Fake) -> None:
    default = {"folderId": "default", "name": "default", "description": ""}
    fake.seed({FOLDERS: [default]})
    _ok(fake.run(EVALS))
    db = fake.db()
    assert [f["name"] for f in db[FOLDERS]] == ["default", "analyst"]
    [dataset] = [d for d in db["datasets"] if d["name"] == "analyst_items"]

    made_by_it = {"id": "8", "entityId": "9", "name": "analyst_relevance", "version": 1}
    db["score_configs"].append(made_by_it)
    db["scorers"].append(made_by_it)
    db["prompts"] = [{**made_by_it, "folderId": db[FOLDERS][1]["folderId"]}]
    db["items"] = [{"datasetId": dataset["id"], "input": "copied"}]
    dataset["itemCount"] = 1
    (fake.state / "db.json").write_text(json.dumps(db))
    _ok(fake.run(EVALS))
    assert fake.writes() == []
    assert fake.db() == db


def test_push_second_run_with_unchanged_files_writes_nothing(fake: _Fake) -> None:
    _ok(fake.run())
    versions = {k: [r.get("version") for r in fake.db()[k]] for k in KINDS}
    _ok(fake.run())
    assert fake.writes() == []
    assert {k: [r.get("version") for r in fake.db()[k]] for k in KINDS} == versions


def test_push_pauses_a_job_whose_file_says_so_and_turns_it_back_on(
    fake: _Fake, tmp_path: Path
) -> None:
    def paused(value: object) -> Path:
        return _broken(
            tmp_path / json.dumps(value).strip('"'),
            "eval_jobs",
            "viking_search_relevance.json",
            {"paused": value},
        )

    _ok(fake.run())
    off = paused(True)
    _ok(fake.run(off))
    [write] = fake.writes()
    assert write["path"].endswith("/pause")
    [job] = fake.db()["eval_jobs"]
    assert job["status"] == "paused" and "paused" not in job
    _ok(fake.run(off))
    assert fake.writes() == []
    _ok(fake.run(paused(False)))
    assert fake.db()["eval_jobs"][0]["status"] == "active"

    refused = fake.run(paused("yes"))
    assert refused.returncode != 0 and "paused must be true or false" in refused.stderr
    assert fake.writes() == []


def test_push_adopts_existing_objects_by_name_without_a_second_post(fake: _Fake) -> None:
    _ok(fake.run())
    before = fake.db()
    db = dict(before)
    db["eval_jobs"] = [{**before["eval_jobs"][0], "samplingValue": 0.5, "status": "paused"}]
    db["datasets"] = [{**before["datasets"][0], "description": "edited in the UI"}]
    (fake.state / "db.json").write_text(json.dumps(db))
    _ok(fake.run())
    assert not [
        w for w in fake.writes() if w["method"] == "POST" and not w["path"].endswith("/activate")
    ]
    after = fake.db()
    assert len(after["eval_jobs"]) == 1
    assert after["eval_jobs"][0]["samplingValue"] == 0.1
    assert after["eval_jobs"][0]["status"] == "active"
    assert after["datasets"][0]["description"] == before["datasets"][0]["description"]
    assert [r["entityId"] for r in after["scorers"]] == [r["entityId"] for r in before["scorers"]]


def test_push_never_activates_an_active_job(fake: _Fake) -> None:
    _ok(fake.run())
    db = fake.db()
    db["eval_jobs"][0]["description"] = "edited"
    (fake.state / "db.json").write_text(json.dumps(db))
    _ok(fake.run())
    assert [w["method"] for w in fake.writes()] == ["PUT"]


def test_push_repoints_the_scorer_when_its_score_config_changes(
    fake: _Fake, tmp_path: Path
) -> None:
    _ok(fake.run())
    evals = tmp_path / "evals"
    _viking_only(evals)
    path = evals / "score_configs" / "viking_search_hit.json"
    path.write_text(json.dumps({**_load(path), "description": "changed"}))
    _ok(fake.run(evals))
    puts = [w["path"].split("/")[3] for w in fake.writes() if w["method"] == "PUT"]
    assert puts == ["score_configs", "scorers"]
    assert "dataType" not in fake.writes()[0]["body"]
    db = fake.db()
    assert db["scorers"][0]["producesScoreConfigVersion"] == db["score_configs"][0]["version"] == 2


def test_push_keeps_the_password_off_command_lines_and_output(fake: _Fake) -> None:
    result = fake.run()
    _ok(result)
    for text in ((fake.state / "argv.jsonl").read_text(), result.stdout, result.stderr):
        assert ROOT_PASSWORD not in text


def _broken(tmp_path: Path, kind: str, name: str, change: dict[str, Any]) -> Path:
    evals = tmp_path / "evals"
    _viking_only(evals)
    path = evals / kind / name
    path.write_text(json.dumps({**_load(path), **change}))
    return evals


def _job_with_operator(operator: str) -> dict[str, Any]:
    job = _load(EVALS / "eval_jobs" / "viking_search_relevance.json")
    job["filterCondition"]["conditions"]["conditions"][0]["operator"] = operator
    return {"filterCondition": job["filterCondition"]}


def _job_with_first_condition(edit: dict[str, Any], drop: str = "") -> dict[str, Any]:
    job = _load(EVALS / "eval_jobs" / "viking_search_relevance.json")
    first = job["filterCondition"]["conditions"]["conditions"][0]
    first.update(edit)
    first.pop(drop, None)
    return {"filterCondition": job["filterCondition"]}


def _filter_broken(case: str) -> dict[str, Any]:
    if case == "missing-operator":
        return _job_with_first_condition({}, drop="operator")
    if case == "null-operator":
        return _job_with_first_condition({"operator": None})
    if case == "unknown-filter-type":
        return _job_with_first_condition({"filterType": "conditon"})
    if case == "empty-group":
        group = {"filterType": "group", "logicalOperator": "AND", "conditions": []}
        return {"filterCondition": {"version": 2, "conditions": group}}
    return {"filterCondition": None}


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("missing-operator", "operator null"),
        ("null-operator", "operator null"),
        ("unknown-filter-type", '"conditon"'),
        ("empty-group", "no conditions"),
        ("missing-filter", "not an object"),
    ],
)
def test_validate_refuses_a_filter_node_it_cannot_check(
    fake: _Fake, tmp_path: Path, case: str, message: str
) -> None:
    change = _filter_broken(case)
    result = fake.run(_broken(tmp_path, "eval_jobs", "viking_search_relevance.json", change))
    assert result.returncode != 0
    assert message in result.stderr
    assert fake.writes() == []


@pytest.mark.parametrize(
    ("kind", "name", "change", "message"),
    [
        ("eval_jobs", "viking_search_relevance.json", _job_with_operator("bogus_op"), "bogus_op"),
        ("eval_jobs", "viking_search_relevance.json", _job_with_operator("Contains"), "Contains"),
        (
            "eval_jobs",
            "viking_search_relevance.json",
            {"scorers": [{"name": "missing", "inputMapping": {}}]},
            "scorers",
        ),
        ("scorers", "viking_search_hit.json", {"scoreConfig": "missing"}, "scoreConfig"),
        ("scorers", "viking_search_hit.json", {"provider": "Nobody"}, "Nobody"),
        ("scorers", "viking_search_hit.json", {"templateFile": "missing.txt"}, "missing.txt"),
    ],
    ids=[
        "unknown-operator",
        "wrong-case-operator",
        "unknown-scorer",
        "unknown-config",
        "unknown-provider",
        "missing-template",
    ],
)
def test_validate_refuses_before_any_write(
    fake: _Fake, tmp_path: Path, kind: str, name: str, change: dict[str, Any], message: str
) -> None:
    result = fake.run(_broken(tmp_path, kind, name, change))
    assert result.returncode != 0
    assert message in result.stderr
    assert fake.writes() == []


def test_validate_refuses_a_changed_data_type_before_any_write(fake: _Fake, tmp_path: Path) -> None:
    _ok(fake.run())
    evals = _broken(tmp_path, "score_configs", "viking_search_hit.json", {"dataType": "boolean"})
    result = fake.run(evals)
    assert result.returncode != 0
    assert "dataType" in result.stderr
    assert fake.writes() == []
