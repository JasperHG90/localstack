"""Tests for scripts/loop_board_sync.py and the workflow that runs it, against a fake GitHub."""

import importlib.util
import json
import re
import shlex
import shutil
import sys
import tarfile
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "loop_board_sync.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "loop-board-sync.yaml"

REPO = "octo/lab"
BOT = "github-actions[bot]"
ISSUE_TOKEN = "issue-token"
BOARD_TOKEN = "board-token"
BOARD = "lab loop"
VIEWS = {"Kanban": "Stage", "Roadmap": "Horizon"}
PLAN_TEXT = "PLAN-TEXT-THAT-STAYS-IN-THE-PLAN"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("loop_board_sync", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FakeGitHub:
    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.links: dict[int, set[int]] = {}
        self.projects: list[dict[str, Any]] = [{"id": "P_1", "title": BOARD, "closed": False}]
        self.fields: dict[str, dict[str, Any]] = {}
        self.refuse_views = False
        self.views: list[dict[str, Any]] = [
            {"id": "V_0", "name": "View 1", "layout": "TABLE_LAYOUT", "column": None}
        ]
        self.items: list[dict[str, Any]] = []
        self.unlisted: list[dict[str, Any]] = []
        self.lag = False
        self.page_size = 100
        self.writes: list[str] = []
        self.calls: list[tuple[str, str]] = []

    def add_issue(self, title: str, body: str, login: str = BOT) -> dict[str, Any]:
        number = len(self.issues) + 1
        issue = {
            "id": 1000 + number,
            "node_id": f"I_{number}",
            "number": number,
            "title": title,
            "body": body,
            "state": "open",
            "state_reason": None,
            "user": {"login": login},
        }
        self.issues.append(issue)
        return issue

    def add_item(self, node_id: str) -> dict[str, Any]:
        item = {"id": f"IT_{node_id}", "content": node_id, "values": {}, "archived": False}
        (self.unlisted if self.lag else self.items).append(item)
        return item

    def issue(self, title: str) -> dict[str, Any]:
        (found,) = [i for i in self.issues if i["title"] == title and i["user"]["login"] == BOT]
        return found

    def values(self, title: str) -> dict[str, Any]:
        node_id = self.issue(title)["node_id"]
        (item,) = [i for i in self.items + self.unlisted if i["content"] == node_id]
        return dict(item["values"])

    def blockers(self, title: str) -> set[int]:
        return self.links.get(self.issue(title)["number"], set())

    def handle(self, request: httpx.Request) -> httpx.Response:
        token = request.headers["Authorization"].removeprefix("Bearer ")
        path = request.url.path
        self.calls.append((token, path))
        payload = json.loads(request.content) if request.content else {}
        if path == "/graphql":
            return self._graphql(payload)
        if request.method != "GET":
            self.writes.append(f"{request.method} {path}")
        if path.startswith("/users/"):
            return self._create_view(path, payload)
        return self._rest(request, path.removeprefix(f"/repos/{REPO}/issues"), payload)

    def _rest(self, request: httpx.Request, path: str, payload: dict[str, Any]) -> httpx.Response:
        if path == "" and request.method == "GET":
            assert request.url.params["state"] == "all"
            page = int(request.url.params.get("page", 1))
            end = page * self.page_size
            headers = {}
            if end < len(self.issues):
                following = request.url.copy_set_param("page", page + 1)
                headers["Link"] = f'<{following}>; rel="next"'
            return httpx.Response(
                200, json=self.issues[end - self.page_size : end], headers=headers
            )
        if path == "":
            return httpx.Response(201, json=self.add_issue(payload["title"], payload["body"]))
        match = re.fullmatch(r"/(\d+)(/dependencies/blocked_by(?:/(\d+))?)?", path)
        assert match, path
        number = int(match[1])
        issue = self.issues[number - 1]
        if not match[2]:
            assert request.method == "PATCH"
            issue.update(payload)
            return httpx.Response(200, json=issue)
        links = self.links.setdefault(number, set())
        if request.method == "POST":
            links.add(payload["issue_id"])
            return httpx.Response(201, json=issue)
        if request.method == "DELETE":
            links.remove(int(match[3]))
            return httpx.Response(200, json=issue)
        return httpx.Response(200, json=[i for i in self.issues if i["id"] in links])

    def _create_view(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        # GitHub answers 404 to the numeric id, 7 here.
        if path != "/users/octo/projectsV2/3/views" or self.refuse_views:
            return httpx.Response(404, json={"message": "Not Found"})
        column = "Status"
        for field_id in payload.get("vertical_group_by", []):
            (column,) = [n for n, f in self.fields.items() if f["databaseId"] == field_id]
        self.add_view(payload["name"], payload["layout"], column)
        return httpx.Response(201, json={})

    def add_view(self, name: str, layout: str, column: str | None) -> None:
        view = {"id": f"V_{name}_{layout}_{column}", "name": name, "column": column}
        self.views.append({**view, "layout": f"{layout.upper()}_LAYOUT"})

    def change_view(self, name: str, layout: str, column: str | None) -> None:
        self.views = [v for v in self.views if v["name"] != name]
        self.add_view(name, layout, column)

    def boards(self) -> dict[str, str]:
        """The column field of each board view, by view name."""
        found = [v for v in self.views if v["layout"] == "BOARD_LAYOUT"]
        assert len({v["name"] for v in found}) == len(found)
        return {v["name"]: v["column"] for v in found}

    def _graphql(self, payload: dict[str, Any]) -> httpx.Response:
        query, v = payload["query"], payload["variables"]
        if query.lstrip().startswith("mutation"):
            name = re.search(r"\{\s*(\w+)\(", query)
            assert name
            self.writes.append(name[1])
            return httpx.Response(200, json={"data": {name[1]: self._mutate(name[1], v)}})
        if "projectsV2(" in query:
            viewer = {
                "id": "U_7",
                "databaseId": 7,
                "login": "octo",
                "projectsV2": {"nodes": self.projects},
            }
            return httpx.Response(200, json={"data": {"viewer": viewer}})
        if "fields(" in query:
            views = [
                {
                    **v,
                    "verticalGroupByFields": {"nodes": [{"name": v["column"]}] * bool(v["column"])},
                }
                for v in self.views
            ]
            project = {
                "number": 3,
                "fields": {"nodes": [{}, *self.fields.values()]},
                "views": {"nodes": views},
            }
            return httpx.Response(200, json={"data": {"node": project}})
        start = int(v["after"] or 0)
        end = start + self.page_size
        everything = "archivedStates: [ARCHIVED, NOT_ARCHIVED]" in query
        listed = [i for i in self.items if everything or not i["archived"]]
        nodes = [self._item_node(i) for i in listed[start:end]]
        page = {"hasNextPage": end < len(listed), "endCursor": str(end)}
        items = {"nodes": nodes, "pageInfo": page}
        return httpx.Response(200, json={"data": {"node": {"items": items}}})

    def _item_node(self, item: dict[str, Any]) -> dict[str, Any]:
        key = {"Stage": "name", "Horizon": "name", "Epic": "text", "Priority": "number"}
        values = {
            f.lower(): {k: item["values"][f]} if f in item["values"] else None
            for f, k in key.items()
        }
        return {
            "id": item["id"],
            "isArchived": item["archived"],
            "content": {"id": item["content"]},
            **values,
        }

    def _mutate(self, name: str, v: dict[str, Any]) -> dict[str, Any]:
        if name == "createProjectV2":
            project = {"id": f"P_{len(self.projects) + 1}", "title": v["title"], "closed": False}
            self.projects.append(project)
            return {"projectV2": project}
        if name == "deleteProjectV2View":
            self.views = [view for view in self.views if view["id"] != v["view"]]
            return {"clientMutationId": None}
        if name == "createProjectV2Field":
            field: dict[str, Any] = {
                "id": f"F_{v['name']}",
                "databaseId": 100 + len(self.fields),
                "name": v["name"],
            }
            if v["type"] == "SINGLE_SELECT":
                assert all(o["color"] and "description" in o for o in v["options"])
                field["options"] = [
                    {"id": f"O_{o['name']}", "name": o["name"]} for o in v["options"]
                ]
            self.fields[v["name"]] = field
            return {"projectV2Field": field}
        if name == "addProjectV2ItemById":
            return {"item": {"id": self.add_item(v["content"])["id"]}}
        (item,) = [i for i in self.items + self.unlisted if i["id"] == v["item"]]
        (field_name,) = [n for n, f in self.fields.items() if f["id"] == v["field"]]
        if name == "clearProjectV2ItemFieldValue":
            del item["values"][field_name]
        else:
            assert name == "updateProjectV2ItemFieldValue"
            ((kind, value),) = v["value"].items()
            item["values"][field_name] = (
                value.removeprefix("O_") if kind == "singleSelectOptionId" else value
            )
        return {"projectV2Item": {"id": item["id"]}}


class Lab:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.github = FakeGitHub()
        self.module = _load()

    def ticket(
        self,
        slug: str,
        stage: str = "stub",
        dropped: bool = False,
        depends_on: tuple[str, ...] = (),
        epic: str | None = None,
        priority: int | None = None,
    ) -> None:
        record = {
            "slug": slug,
            "stage": stage,
            "dropped": dropped,
            "commit_sha": None,
            "intent": {"epic": epic, "depends_on": list(depends_on), "priority": priority},
        }
        tickets = self.root / ".loop" / "tickets"
        tickets.mkdir(parents=True, exist_ok=True)
        (tickets / f"{slug}.json").write_text(json.dumps(record))
        plan = self.root / ".loop" / "plans" / slug
        plan.mkdir(parents=True, exist_ok=True)
        front = yaml.safe_dump({"title": f"Plan: {slug}", "description": f"What {slug} is for."})
        (plan / "README.md").write_text(f"---\n{front}---\n\n## Intent\n\n{PLAN_TEXT}\n")

    def write(self, path: str, text: str) -> None:
        file = self.root / ".loop" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def events(self, slug: str, name: str, *events: dict[str, Any]) -> None:
        path = f"events/{slug}/{name}.jsonl"
        self.write(path, "".join(json.dumps(event) + "\n" for event in events))

    def spike(self, slug: str, n: int, question: str) -> None:
        front = yaml.safe_dump({"description": question})
        self.write(f"spikes/{slug}/{n}/README.md", f"---\n{front}---\n\nOutcome.\n")

    def records(self, slug: str) -> None:
        """One record of each kind, as loose files."""
        self.write(f"evals/{slug}/README.md", "rows")
        self.write(f"reflections/{slug}.md", "lesson")
        self.spike(slug, 1, "Does it hold?")
        reviews = [("plan-reviewer", 1, "pass", 0), ("reviewer", 1, "fix", 2)]
        reviews.append(("reviewer", 2, "pass", 0))
        for name, n, verdict, _ in reviews:
            self.write(f"verdicts/{slug}/{name}-r{n}-1.md", verdict)
        self.events(slug, "findings", *(_verdict(*review) for review in reviews))
        self.events(
            slug,
            "judgements",
            _judgement("j-1", "plan.split", "no"),
            {**_judgement("j-2", "review.again", "yes", "fallback: no service"), "answer": None},
            {"kind": "judgement-label", "judgement": "j-1", "label": "no"},
        )

    def pack(self, slug: str) -> None:
        """Move the files loopctl archives into the ticket's pack."""
        (self.root / ".loop/archive").mkdir(exist_ok=True)
        with tarfile.open(self.root / f".loop/archive/{slug}.tar.gz", "w:gz") as tar:
            for folder in ("evals", "spikes", "verdicts"):
                path = f".loop/{folder}/{slug}"
                tar.add(self.root / path, path)
                shutil.rmtree(self.root / path)

    def body(self, slug: str) -> str:
        body: str = self.github.issue(slug)["body"]
        return body

    def sync(self) -> list[str]:
        self.github.writes.clear()
        transport = httpx.MockTransport(self.github.handle)
        with (
            self.module.client(ISSUE_TOKEN, transport) as issues,
            self.module.client(BOARD_TOKEN, transport) as board,
        ):
            self.module.sync(self.root, REPO, BOARD, issues, board)
        return list(self.github.writes)


def _verdict(name: str, n: int, verdict: str, findings: int) -> dict[str, Any]:
    return {
        "kind": "verdict",
        "pass_name": name,
        "n": n,
        "verdict": verdict,
        "findings": [{"disposition": "open"}] * findings + [{"disposition": "resolved"}],
    }


def _judgement(id_: str, point: str, answer: str, taken: str = "acted") -> dict[str, Any]:
    return {
        "kind": "judgement",
        "id": id_,
        "point": point,
        "subject": "reviewer",
        "answer": answer,
        "acted_answer": answer,
        "taken": taken,
    }


def _ledger_links(body: str) -> list[str]:
    return re.findall(rf"\(https://github.com/{REPO}/blob/loop-state/([^)]+)\)", body)


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Lab:
    lab = Lab(tmp_path)
    monkeypatch.setattr(lab.module, "WRITE_PAUSE_SECONDS", 0)
    return lab


def test_closed_tickets_get_a_closed_issue_and_a_card(lab: Lab) -> None:
    lab.ticket("finished", "done")
    lab.ticket("dropped-build", "building", dropped=True)
    lab.sync()
    for slug, reason, stage in (
        ("finished", "completed", "done"),
        ("dropped-build", "not_planned", "dropped"),
    ):
        issue = lab.github.issue(slug)
        assert (issue["state"], issue["state_reason"]) == ("closed", reason)
        assert lab.github.values(slug) == {"Stage": stage}


def test_closed_tickets_past_the_cap_wait_for_the_next_run(lab: Lab) -> None:
    closed = [f"closed-{n:02}" for n in range(60)]
    for slug in closed:
        lab.ticket(slug, "done")
    lab.ticket("open-1")
    lab.ticket("open-2")
    lab.sync()
    titles = [i["title"] for i in lab.github.issues]
    assert titles == [*closed[:50], "open-1", "open-2"]
    lab.sync()
    assert sorted(i["title"] for i in lab.github.issues) == [*closed, "open-1", "open-2"]
    assert len(lab.github.items) == 62
    assert {lab.github.issue(slug)["state"] for slug in closed} == {"closed"}
    assert lab.sync() == []


def test_an_issue_says_how_its_ticket_ended(lab: Lab) -> None:
    pull = f"https://github.com/{REPO}/pull/7"
    lab.ticket("by-pull", "done")
    lab.events("by-pull", "lifecycle", {"kind": "land", "sha": "a" * 40, "pr": pull})
    lab.ticket("by-commit", "done")
    lab.events("by-commit", "lifecycle", {"kind": "land", "sha": "b" * 40})
    lab.ticket("unwanted", dropped=True)
    lab.events("unwanted", "lifecycle", {"kind": "drop", "reason": "Replaced by by-pull."})
    lab.sync()
    assert pull in lab.body("by-pull")
    assert f"https://github.com/{REPO}/commit/{'b' * 40}" in lab.body("by-commit")
    assert "Replaced by by-pull." in lab.body("unwanted")


def test_an_issue_lists_each_kind_of_record(lab: Lab) -> None:
    lab.ticket("full", "building")
    lab.records("full")
    lab.sync()
    body = lab.body("full")
    assert set(_ledger_links(body)) == {
        ".loop/plans/full/README.md",
        ".loop/evals/full/README.md",
        ".loop/events/full/judgements.jsonl",
        ".loop/reflections/full.md",
        ".loop/spikes/full/1/README.md",
        ".loop/verdicts/full/plan-reviewer-r1-1.md",
        ".loop/verdicts/full/reviewer-r1-1.md",
        ".loop/verdicts/full/reviewer-r2-1.md",
    }
    for line in (
        r"- \[plan-reviewer, round 1\]\(.*\): pass, 0 open finding\(s\)",
        r"- \[reviewer, round 1\]\(.*reviewer-r1-1\.md\): fix, 2 open finding\(s\)",
        r"- \[reviewer, round 2\]\(.*reviewer-r2-1\.md\): pass, 0 open finding\(s\)",
        r"- \[Spike 1\]\(.*\): Does it hold\?",
        r"- `plan\.split` on reviewer: no",
        r"- `review\.again` on reviewer: yes \(fallback: no service\)",
    ):
        assert re.search(f"^{line}$", body, re.M), line


def test_each_review_of_one_round_links_its_own_verdict(lab: Lab) -> None:
    lab.ticket("twice", "fixing")
    for k, verdict in enumerate(("fail", "pass"), start=1):
        lab.write(f"verdicts/twice/reviewer-r1-{k}.md", verdict)
    lab.events(
        "twice", "findings", _verdict("reviewer", 1, "fail", 1), _verdict("reviewer", 1, "pass", 0)
    )
    lab.sync()
    links = re.findall(r"/(reviewer-r1-\d)\.md\): (\w+), (\d) open", lab.body("twice"))
    assert links == [("reviewer-r1-1", "fail", "1"), ("reviewer-r1-2", "pass", "0")]


def test_an_issue_lists_the_judgement_that_routed_its_ask(lab: Lab) -> None:
    lab.ticket("planned")
    lab.ticket("quick")
    lab.events(
        "untracked",
        "judgements",
        _judgement("j-1", "ask.route", "loop"),
        _judgement("j-2", "ask.route", "inline"),
        {"kind": "judgement-link", "judgement": "j-1", "ticket": "planned"},
        {"kind": "judgement-link", "judgement": "j-2", "ticket": "quick"},
    )
    lab.sync()
    for slug, answer in (("planned", "loop"), ("quick", "inline")):
        assert re.findall(r"`ask\.route` on \w+: (\w+)", lab.body(slug)) == [answer]


def test_a_packed_ticket_lists_its_records_without_dead_links(lab: Lab) -> None:
    lab.ticket("old", "done")
    lab.records("old")
    lab.pack("old")
    lab.sync()
    body = lab.body("old")
    assert "- reviewer, round 1: fix, 2 open finding(s)" in body
    assert "- Spike 1: Does it hold?" in body
    links = _ledger_links(body)
    assert ".loop/archive/old.tar.gz" in links
    assert [path for path in links if not (lab.root / path).exists()] == []


def test_a_ticket_without_a_plan_does_not_stop_the_sync(lab: Lab) -> None:
    lab.ticket("a-lost-plan", "done")
    shutil.rmtree(lab.root / ".loop/plans/a-lost-plan")
    lab.ticket("b-stub")
    lab.sync()
    assert lab.github.values("a-lost-plan") == {"Stage": "done"}
    assert lab.github.values("b-stub") == {"Stage": "stub", "Horizon": "Next"}
    assert _ledger_links(lab.body("a-lost-plan")) == []


def test_an_issue_names_no_signer_or_grantor(lab: Lab) -> None:
    signer = "human:signer-acct@example.com"
    lab.ticket("unwanted", dropped=True)
    path = lab.root / ".loop/tickets/unwanted.json"
    record = json.loads(path.read_text())
    path.write_text(json.dumps({**record, "signoff": {"signer": signer}}))
    lab.events(
        "unwanted",
        "lifecycle",
        {"kind": "signoff", "signer": signer},
        {"kind": "transition", "by": signer},
        {"kind": "grant", "by": signer},
        {"kind": "done", "by": signer},
        {"kind": "drop", "by": signer, "reason": "Not needed."},
    )
    lab.events("unwanted", "findings", {"kind": "waive", "by": signer, "reason": "fine"})
    lab.events(
        "unwanted",
        "judgements",
        {**_judgement("j-1", "plan.split", "no"), "by": signer},
        {"kind": "judgement-label", "judgement": "j-1", "label": "no", "by": signer},
    )
    lab.sync()
    assert "Not needed." in lab.body("unwanted")
    assert "signer-acct" not in json.dumps(lab.github.issues)


def test_issue_carries_slug_description_and_plan_link_only(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    (issue,) = lab.github.issues
    assert issue["title"] == "a-stub"
    assert "What a-stub is for." in issue["body"]
    assert f"{REPO}/blob/loop-state/.loop/plans/a-stub/README.md)" in issue["body"]
    assert PLAN_TEXT not in issue["body"]


def test_a_record_cannot_mention_a_github_user(lab: Lab) -> None:
    lab.ticket("a-stub", dropped=True)
    lab.write("plans/a-stub/README.md", "---\ndescription: Ask @octocat first.\n---\n")
    lab.events("a-stub", "lifecycle", {"kind": "drop", "reason": "Said @octocat."})
    lab.spike("a-stub", 1, "Does @octocat agree?")
    lab.sync()
    assert "@octocat" not in lab.body("a-stub")
    assert lab.body("a-stub").count("octocat") == 3
    assert lab.sync() == []


def test_second_sync_writes_nothing(lab: Lab) -> None:
    lab.ticket("base", "planning", epic="demo-epic", priority=1)
    lab.ticket("next", depends_on=("base",))
    assert lab.sync()
    assert lab.github.blockers("next")
    assert lab.sync() == []


def test_second_sync_of_a_full_record_writes_nothing(lab: Lab) -> None:
    lab.ticket("open", "building")
    lab.records("open")
    lab.ticket("packed", "done")
    lab.records("packed")
    lab.pack("packed")
    lab.ticket("unwanted", dropped=True)
    lab.events("unwanted", "lifecycle", {"kind": "drop", "reason": "Not needed."})
    lab.sync()
    assert len(lab.github.issues) == 3
    assert lab.sync() == []


def test_issue_on_a_later_page_is_not_duplicated(lab: Lab) -> None:
    lab.ticket("a-stub")
    for n in range(3):
        lab.github.add_issue(f"other {n}", "", login="someone")
    lab.sync()
    lab.github.page_size = 2
    assert lab.sync() == []
    assert len(lab.github.issues) == 4


def test_issue_closes_with_its_ticket(lab: Lab) -> None:
    lab.ticket("built", "building")
    lab.ticket("unwanted", "planning")
    lab.sync()
    lab.ticket("built", "done")
    lab.ticket("unwanted", "planning", dropped=True)
    lab.sync()
    for slug, reason, stage in (
        ("built", "completed", "done"),
        ("unwanted", "not_planned", "dropped"),
    ):
        issue = lab.github.issue(slug)
        assert (issue["state"], issue["state_reason"]) == ("closed", reason)
        assert lab.github.values(slug) == {"Stage": stage}
    assert lab.sync() == []


def test_blocked_by_links_match_open_dependencies(lab: Lab) -> None:
    lab.ticket("base")
    lab.ticket("finished", "done")
    lab.ticket("next", depends_on=("base", "finished"))
    lab.sync()
    assert lab.github.blockers("next") == {lab.github.issue("base")["id"]}
    assert lab.github.blockers("base") == set()
    lab.ticket("next")
    lab.sync()
    assert lab.github.blockers("next") == set()


def test_a_blocker_added_by_hand_stays(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    other = lab.github.add_issue("other", "", login="someone")
    lab.github.links[lab.github.issue("a-stub")["number"]] = {other["id"]}
    assert lab.sync() == []


def test_issues_the_sync_does_not_own_are_left_alone(lab: Lab) -> None:
    states = {
        "open-one": ("stub", False),
        "done-one": ("done", False),
        "dropped-one": ("stub", True),
    }
    for slug, (stage, dropped) in states.items():
        lab.ticket(slug, stage, dropped)
        lab.github.add_issue(f"copy of {slug}", lab.module.marker(slug), login="stranger")
    lab.github.add_issue("open-one, says the bot", "no marker here")
    before = json.dumps(lab.github.issues)
    lab.sync()
    assert json.dumps(lab.github.issues[:4]) == before
    assert sorted(i["title"] for i in lab.github.issues[4:]) == sorted(states)
    own = [i["node_id"] for i in lab.github.issues[4:]]
    assert [i["content"] for i in lab.github.items] == own
    assert not any(lab.github.links.values())


def test_hand_edits_on_github_are_overwritten(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    issue = lab.github.issue("a-stub")
    body = issue["body"]
    issue.update(title="mine now", body=body + "\nedited", state="closed", state_reason="completed")
    lab.github.items[0]["values"]["Stage"] = "building"
    lab.sync()
    assert len(lab.github.issues) == 1
    assert (issue["title"], issue["body"], issue["state"]) == ("a-stub", body, "open")
    assert lab.github.values("a-stub")["Stage"] == "stub"


def test_horizon_follows_stage_and_open_blockers(lab: Lab) -> None:
    lab.ticket("base")
    lab.ticket("finished", "done")
    lab.ticket("dropped", dropped=True)
    lab.ticket("started", "planning", depends_on=("base",))
    lab.ticket("waiting", depends_on=("base",))
    lab.ticket("after-done", depends_on=("finished",))
    lab.ticket("after-dropped", depends_on=("dropped",))
    lab.sync()
    horizon = {i["title"]: lab.github.values(i["title"]).get("Horizon") for i in lab.github.issues}
    assert horizon == {
        "base": "Next",
        "finished": None,
        "dropped": None,
        "started": "Now",
        "waiting": "Later",
        "after-done": "Next",
        "after-dropped": "Next",
    }


def test_board_fields_match_the_ticket_record(lab: Lab) -> None:
    lab.ticket("full", "planning", epic="demo-epic", priority=1)
    lab.ticket("bare")
    lab.sync()
    full = {"Stage": "planning", "Epic": "demo-epic", "Priority": 1, "Horizon": "Now"}
    assert lab.github.values("full") == full
    assert lab.github.values("bare") == {"Stage": "stub", "Horizon": "Next"}
    lab.ticket("full", "planning")
    lab.sync()
    assert lab.github.values("full") == {"Stage": "planning", "Horizon": "Now"}


def test_new_item_fields_are_set_before_the_board_lists_it(lab: Lab) -> None:
    lab.github.lag = True
    lab.ticket("a-stub")
    lab.sync()
    assert lab.github.items == []
    assert len(lab.github.unlisted) == 1
    assert lab.github.values("a-stub") == {"Stage": "stub", "Horizon": "Next"}


def test_an_archived_card_is_left_alone(lab: Lab) -> None:
    lab.ticket("finished", "done")
    lab.ticket("a-stub")
    lab.sync()
    for item in lab.github.items:
        item["archived"] = True
    assert lab.sync() == []
    lab.ticket("a-stub", "planning")
    assert not [write for write in lab.sync() if "Project" in write]


def test_foreign_board_items_are_left_alone(lab: Lab) -> None:
    foreign = lab.github.add_issue("not a ticket", "", login="someone")
    item = lab.github.add_item(foreign["node_id"])
    item["values"]["Stage"] = "stub"
    before = json.dumps(item)
    lab.ticket("a-stub")
    lab.sync()
    assert json.dumps(lab.github.items[0]) == before
    assert len(lab.github.items) == 2


@pytest.mark.parametrize(
    "others",
    [
        [],
        [
            {"id": "P_8", "title": BOARD, "closed": True},
            {"id": "P_9", "title": f"{BOARD} two", "closed": False},
        ],
    ],
)
def test_a_missing_project_is_created_by_title(lab: Lab, others: list[dict[str, Any]]) -> None:
    lab.github.projects = list(others)
    before = json.dumps(others)
    lab.ticket("a-stub")
    lab.sync()
    *kept, created = lab.github.projects
    assert json.dumps(kept) == before
    assert (created["title"], created["closed"]) == (BOARD, False)
    assert set(lab.github.fields) == {"Stage", "Epic", "Priority", "Horizon"}
    assert lab.github.values("a-stub") == {"Stage": "stub", "Horizon": "Next"}


def test_a_new_project_gets_both_board_views(lab: Lab) -> None:
    lab.github.projects = []
    lab.ticket("a-stub")
    lab.sync()
    assert lab.github.boards() == VIEWS


def test_second_sync_after_building_the_project_writes_nothing(lab: Lab) -> None:
    lab.github.projects = []
    lab.ticket("a-stub")
    assert "createProjectV2" in lab.sync()
    assert lab.sync() == []
    assert len(lab.github.projects) == 1


@pytest.mark.parametrize("name", VIEWS)
@pytest.mark.parametrize("change", ["other column", "table", "table with the right column"])
def test_a_changed_view_is_replaced(lab: Lab, name: str, change: str) -> None:
    layout, column = {
        "other column": ("board", "Status"),
        "table": ("table", None),
        "table with the right column": ("table", VIEWS[name]),
    }[change]
    lab.ticket("a-stub")
    lab.sync()
    lab.github.change_view(name, layout, column)
    lab.sync()
    assert lab.github.boards() == VIEWS
    assert [v["name"] for v in lab.github.views].count(name) == 1
    assert lab.sync() == []


def test_a_view_is_deleted_only_after_its_replacement_exists(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    lab.github.change_view("Kanban", "board", "Horizon")
    lab.github.refuse_views = True
    with pytest.raises(SystemExit, match="404"):
        lab.sync()
    assert lab.github.boards()["Kanban"] == "Horizon"
    lab.github.refuse_views = False
    assert lab.sync() == ["POST /users/octo/projectsV2/3/views", "deleteProjectV2View"]


def test_a_stale_view_beside_its_replacement_is_deleted(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    lab.github.add_view("Kanban", "board", "Horizon")
    assert lab.sync() == ["deleteProjectV2View"]
    assert lab.github.boards() == VIEWS


def test_views_with_other_names_are_left_alone(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    lab.github.add_view("Mine", "board", "Horizon")
    lab.github.change_view("Kanban", "board", "Horizon")
    before = [dict(v) for v in lab.github.views if v["name"] not in VIEWS]
    lab.sync()
    assert [v for v in lab.github.views if v["name"] not in VIEWS] == before
    assert {v["name"] for v in before} == {"View 1", "Mine"}
    assert lab.github.boards() == {**VIEWS, "Mine": "Horizon"}


def test_views_are_created_under_the_owners_login(lab: Lab) -> None:
    lab.ticket("a-stub")
    lab.sync()
    paths = [path for _, path in lab.github.calls if path.startswith("/users/")]
    assert paths == ["/users/octo/projectsV2/3/views"] * 2


def test_view_calls_carry_only_the_board_token(lab: Lab) -> None:
    lab.github.projects = []
    lab.ticket("a-stub")
    lab.sync()
    assert {(token, path.split("/")[1]) for token, path in lab.github.calls} == {
        (ISSUE_TOKEN, "repos"),
        (BOARD_TOKEN, "graphql"),
        (BOARD_TOKEN, "users"),
    }


def test_each_token_is_used_only_for_its_own_side(lab: Lab) -> None:
    lab.ticket("base")
    lab.ticket("next", depends_on=("base",))
    lab.sync()
    assert {(token, path.split("/")[1]) for token, path in lab.github.calls} == {
        (ISSUE_TOKEN, "repos"),
        (BOARD_TOKEN, "graphql"),
        (BOARD_TOKEN, "users"),
    }


def test_an_empty_ledger_stops_the_sync(lab: Lab) -> None:
    with pytest.raises(SystemExit, match="no tickets"):
        lab.sync()
    assert lab.github.calls == []


def test_a_graphql_error_stops_the_sync(lab: Lab) -> None:
    def refuse(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": None, "errors": [{"message": "no scope"}]})

    with lab.module.client(BOARD_TOKEN, httpx.MockTransport(refuse)) as board:
        with pytest.raises(SystemExit, match="no scope"):
            lab.module.Board(board, BOARD)


def _workflow() -> tuple[dict[Any, Any], dict[str, Any]]:
    workflow: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text())
    (job,) = workflow["jobs"].values()
    return workflow, job


def test_workflow_runs_hourly_and_by_hand_only() -> None:
    workflow, _ = _workflow()
    # PyYAML reads the bare key `on` as the boolean True.
    triggers = workflow[True]
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    (entry,) = triggers["schedule"]
    minute, *rest = entry["cron"].split()
    assert 0 <= int(minute) < 60
    assert rest == ["*"] * 4


def test_workflow_permissions_are_minimal() -> None:
    workflow, job = _workflow()
    permissions = job.get("permissions", workflow.get("permissions"))
    assert permissions == {"contents": "read", "issues": "write"}


def test_workflow_runs_the_script_on_loop_state() -> None:
    _, job = _workflow()
    checkouts = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    (state,) = [s["with"] for s in checkouts if s.get("with", {}).get("ref") == "loop-state"]
    (run,) = [s for s in job["steps"] if "scripts/loop_board_sync.py" in s.get("run", "")]
    assert state["path"] in run["run"].split()
    assert run["env"]["GITHUB_TOKEN"] == "${{ github.token }}"
    assert run["env"]["LOOP_BOARD_TOKEN"] == "${{ secrets.LOOP_BOARD_TOKEN }}"
    assert WORKFLOW.read_text().count("secrets.") == 1


def test_workflow_names_the_board_by_title() -> None:
    _, job = _workflow()
    (run,) = [s["run"] for s in job["steps"] if "scripts/loop_board_sync.py" in s.get("run", "")]
    # uv has a --project option too, before the script.
    words = shlex.split(run.partition("scripts/loop_board_sync.py")[2])
    assert words[words.index("--project") + 1] == "localstack loop"


def test_workflow_checks_out_every_folder_the_script_reads(lab: Lab, tmp_path: Path) -> None:
    lab.ticket("open", "building")
    lab.records("open")
    lab.ticket("packed", "done")
    lab.records("packed")
    lab.pack("packed")
    _, job = _workflow()
    (folders,) = [
        s["with"]["sparse-checkout"].split()
        for s in job["steps"]
        if s.get("with", {}).get("ref") == "loop-state"
    ]
    checkout = tmp_path / "checkout"
    for folder in folders:
        if (lab.root / folder).exists():
            shutil.copytree(lab.root / folder, checkout / folder)

    def bodies(ledger: Path) -> list[str]:
        tickets = lab.module.read_tickets(ledger)
        return [lab.module.issue_body(ledger, REPO, t) for t in tickets.values()]

    whole = bodies(lab.root)
    assert bodies(checkout) == whole
    linked = {path.split("/")[1] for body in whole for path in _ledger_links(body)}
    assert {"plans", "evals", "verdicts", "spikes", "reflections", "archive"} <= linked
