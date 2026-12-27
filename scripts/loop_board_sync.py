"""Make GitHub's issues and one Projects board match the loop's open tickets.

  python scripts/loop_board_sync.py LEDGER --repo OWNER/NAME --project N

LEDGER is a checkout of the loop-state branch, which loopctl pushes. The sync
only reads it: edits made on GitHub are overwritten. Issues are written with
GITHUB_TOKEN. GitHub does not let that token reach a project, so the board uses
LOOP_BOARD_TOKEN, a classic token with only the project scope.

Anyone can open an issue on a public repository, so the sync trusts its marker
only in an issue that its own bot account opened.
"""

import argparse
import json
import os
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import yaml

BOT = "github-actions[bot]"
MARKER = re.compile(r"<!-- loop-ticket: ([a-z0-9-]+) -->")
# GitHub asks for a second between writes, or its secondary rate limit refuses them.
WRITE_PAUSE_SECONDS = 1.0

STAGES = {
    "stub": "GRAY",
    "planning": "BLUE",
    "ready": "BLUE",
    "building": "YELLOW",
    "verifying": "YELLOW",
    "fixing": "ORANGE",
    "blocked": "RED",
    "done": "GREEN",
    "dropped": "GRAY",
}
HORIZONS = {"Now": "GREEN", "Next": "BLUE", "Later": "GRAY"}
FIELDS: dict[str, tuple[str, dict[str, str]]] = {
    "Stage": ("SINGLE_SELECT", STAGES),
    "Epic": ("TEXT", {}),
    "Priority": ("NUMBER", {}),
    "Horizon": ("SINGLE_SELECT", HORIZONS),
}

PROJECT = """query($number: Int!) { viewer { projectV2(number: $number) {
  id
  fields(first: 100) { nodes {
    ... on ProjectV2FieldCommon { id name }
    ... on ProjectV2SingleSelectField { options { id name } }
  } }
} } }"""
ITEMS = """query($project: ID!, $after: String) { node(id: $project) { ... on ProjectV2 {
  items(first: 100, after: $after) {
    pageInfo { hasNextPage endCursor }
    nodes {
      id
      content { ... on Issue { id } }
      stage: fieldValueByName(name: "Stage") {
        ... on ProjectV2ItemFieldSingleSelectValue { name } }
      epic: fieldValueByName(name: "Epic") { ... on ProjectV2ItemFieldTextValue { text } }
      priority: fieldValueByName(name: "Priority") {
        ... on ProjectV2ItemFieldNumberValue { number } }
      horizon: fieldValueByName(name: "Horizon") {
        ... on ProjectV2ItemFieldSingleSelectValue { name } }
    }
  }
} } }"""
CREATE_FIELD = """mutation($project: ID!, $name: String!, $type: ProjectV2CustomFieldType!,
    $options: [ProjectV2SingleSelectFieldOptionInput!]) {
  createProjectV2Field(input: {
    projectId: $project, name: $name, dataType: $type, singleSelectOptions: $options
  }) { projectV2Field {
    ... on ProjectV2FieldCommon { id name }
    ... on ProjectV2SingleSelectField { options { id name } }
  } }
}"""
ADD_ITEM = """mutation($project: ID!, $content: ID!) {
  addProjectV2ItemById(input: {projectId: $project, contentId: $content}) { item { id } }
}"""
SET_VALUE = """mutation($project: ID!, $item: ID!, $field: ID!, $value: ProjectV2FieldValue!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $project, itemId: $item, fieldId: $field, value: $value
  }) { projectV2Item { id } }
}"""
CLEAR_VALUE = """mutation($project: ID!, $item: ID!, $field: ID!) {
  clearProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $field}) {
    projectV2Item { id }
  }
}"""


@dataclass(frozen=True)
class Ticket:
    slug: str
    stage: str
    dropped: bool
    depends_on: tuple[str, ...]
    epic: str | None
    priority: int | None

    @property
    def open(self) -> bool:
        # A dropped ticket keeps the stage it was dropped in.
        return self.stage != "done" and not self.dropped


def read_tickets(ledger: Path) -> dict[str, Ticket]:
    tickets = {}
    for path in sorted((ledger / ".loop" / "tickets").glob("*.json")):
        record = json.loads(path.read_text())
        intent = record["intent"]
        tickets[record["slug"]] = Ticket(
            slug=record["slug"],
            stage=record["stage"],
            dropped=record["dropped"],
            depends_on=tuple(intent["depends_on"]),
            epic=intent["epic"],
            priority=intent["priority"],
        )
    if not tickets:
        raise SystemExit(f"loop-board-sync: no tickets under {ledger}/.loop/tickets")
    return tickets


def open_blockers(ticket: Ticket, tickets: dict[str, Ticket]) -> list[str]:
    return [
        slug for slug in ticket.depends_on if slug in tickets and tickets[slug].open
    ]


def marker(slug: str) -> str:
    return f"<!-- loop-ticket: {slug} -->"


def issue_body(ledger: Path, repo: str, slug: str) -> str:
    plan = f".loop/plans/{slug}/README.md"
    front_matter = (ledger / plan).read_text().split("---\n")[1]
    description = yaml.safe_load(front_matter)["description"]
    # An empty comment after @ stops GitHub from notifying a user of that name.
    description = description.replace("@", "@<!-- -->")
    return (
        f"{marker(slug)}\n{description}\n\n"
        f"[Plan](https://github.com/{repo}/blob/loop-state/{plan})\n\n"
        "The loop writes this issue. Edits made here are overwritten."
    )


def client(token: str, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        base_url="https://api.github.com",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30,
        transport=transport,
    )


def _checked(response: httpx.Response) -> httpx.Response:
    if response.is_error:
        request = response.request
        raise SystemExit(
            f"loop-board-sync: {request.method} {request.url.path} "
            f"returned {response.status_code}: {response.text}"
        )
    return response


class Issues:
    def __init__(self, http: httpx.Client, repo: str) -> None:
        self._http = http
        self._path = f"/repos/{repo}/issues"

    def _pages(self, path: str, **params: str) -> Iterator[dict[str, Any]]:
        response = _checked(self._http.get(path, params={"per_page": "100", **params}))
        yield from response.json()
        while "next" in response.links:
            response = _checked(self._http.get(response.links["next"]["url"]))
            yield from response.json()

    def _write(
        self, method: str, path: str, payload: dict[str, Any] | None = None
    ) -> Any:
        time.sleep(WRITE_PAUSE_SECONDS)
        return _checked(self._http.request(method, path, json=payload)).json()

    def owned(self) -> dict[str, dict[str, Any]]:
        """The issues this sync opened, by slug."""
        found: dict[str, dict[str, Any]] = {}
        for issue in self._pages(self._path, state="all", direction="asc"):
            match = MARKER.match(issue["body"] or "")
            if match and issue["user"]["login"] == BOT:
                found.setdefault(match[1], issue)
        return found

    def create(self, title: str, body: str) -> dict[str, Any]:
        issue: dict[str, Any] = self._write(
            "POST", self._path, {"title": title, "body": body}
        )
        return issue

    def update(self, issue: dict[str, Any], wanted: dict[str, Any]) -> None:
        if any(issue[key] != value for key, value in wanted.items()):
            self._write("PATCH", f"{self._path}/{issue['number']}", wanted)

    def set_blockers(
        self, issue: dict[str, Any], wanted: set[int], owned: set[int]
    ) -> None:
        path = f"{self._path}/{issue['number']}/dependencies/blocked_by"
        current = {blocker["id"] for blocker in self._pages(path)}
        for blocker in sorted(wanted - current):
            self._write("POST", path, {"issue_id": blocker})
        for blocker in sorted((current & owned) - wanted):
            self._write("DELETE", f"{path}/{blocker}")


class Board:
    def __init__(self, http: httpx.Client, number: int) -> None:
        self._http = http
        project = self._query(PROJECT, number=number)["viewer"]["projectV2"]
        self._id: str = project["id"]
        self._fields = {f["name"]: f for f in project["fields"]["nodes"] if f}

    def _query(self, query: str, **variables: Any) -> dict[str, Any]:
        payload = {"query": query, "variables": variables}
        answer = _checked(self._http.post("/graphql", json=payload)).json()
        if answer.get("errors"):
            raise SystemExit(f"loop-board-sync: GraphQL: {answer['errors']}")
        data: dict[str, Any] = answer["data"]
        return data

    def _write(self, query: str, **variables: Any) -> dict[str, Any]:
        time.sleep(WRITE_PAUSE_SECONDS)
        return self._query(query, project=self._id, **variables)

    def ensure_fields(self) -> None:
        for name, (kind, colors) in FIELDS.items():
            if name in self._fields:
                continue
            variables: dict[str, Any] = {"name": name, "type": kind}
            if colors:
                variables["options"] = [
                    {"name": option, "color": color, "description": ""}
                    for option, color in colors.items()
                ]
            created = self._write(CREATE_FIELD, **variables)
            self._fields[name] = created["createProjectV2Field"]["projectV2Field"]

    def items(self) -> dict[str, dict[str, Any]]:
        """The board's issues, by issue node id."""
        found = {}
        after = None
        while True:
            page = self._query(ITEMS, project=self._id, after=after)["node"]["items"]
            for node in page["nodes"]:
                if node["content"]:
                    found[node["content"].get("id")] = node
            if not page["pageInfo"]["hasNextPage"]:
                return found
            after = page["pageInfo"]["endCursor"]

    def add(self, node_id: str) -> dict[str, Any]:
        # GitHub lists a new item only after a delay, so use the id it returns.
        added = self._write(ADD_ITEM, content=node_id)
        item: dict[str, Any] = added["addProjectV2ItemById"]["item"]
        return item

    def set_values(self, item: dict[str, Any], wanted: dict[str, Any]) -> None:
        for name, value in wanted.items():
            current = next(iter((item.get(name.lower()) or {}).values()), None)
            if value == current:
                continue
            field = self._fields[name]
            if value is None:
                self._write(CLEAR_VALUE, item=item["id"], field=field["id"])
            else:
                self._write(
                    SET_VALUE,
                    item=item["id"],
                    field=field["id"],
                    value=_field_value(field, value),
                )


def _field_value(field: dict[str, Any], value: Any) -> dict[str, Any]:
    kind, _ = FIELDS[field["name"]]
    if kind == "TEXT":
        return {"text": value}
    if kind == "NUMBER":
        return {"number": value}
    options = {option["name"]: option["id"] for option in field["options"]}
    if value not in options:
        raise SystemExit(
            f"loop-board-sync: field {field['name']} has no option {value!r}"
        )
    return {"singleSelectOptionId": options[value]}


def board_values(ticket: Ticket, tickets: dict[str, Ticket]) -> dict[str, Any]:
    stage, horizon = ticket.stage, None
    if ticket.dropped:
        stage = "dropped"
    elif ticket.open and ticket.stage != "stub":
        horizon = "Now"
    elif ticket.open:
        horizon = "Later" if open_blockers(ticket, tickets) else "Next"
    return {
        "Stage": stage,
        "Epic": ticket.epic,
        "Priority": ticket.priority,
        "Horizon": horizon,
    }


def sync_issues(
    ledger: Path, repo: str, tickets: dict[str, Ticket], issues: Issues
) -> dict[str, dict[str, Any]]:
    owned = issues.owned()
    for ticket in tickets.values():
        issue = owned.get(ticket.slug)
        if ticket.open:
            wanted = {
                "title": ticket.slug,
                "body": issue_body(ledger, repo, ticket.slug),
            }
            if issue:
                issues.update(issue, {**wanted, "state": "open"})
            else:
                owned[ticket.slug] = issues.create(**wanted)
        elif issue:
            reason = "not_planned" if ticket.dropped else "completed"
            issues.update(issue, {"state": "closed", "state_reason": reason})
    ids = {issue["id"] for issue in owned.values()}
    for ticket in tickets.values():
        if ticket.open:
            blockers = {owned[slug]["id"] for slug in open_blockers(ticket, tickets)}
            issues.set_blockers(owned[ticket.slug], blockers, ids)
    return owned


def sync_board(
    tickets: dict[str, Ticket], owned: dict[str, dict[str, Any]], board: Board
) -> None:
    board.ensure_fields()
    items = board.items()
    for ticket in tickets.values():
        if ticket.slug not in owned:
            continue
        node_id = owned[ticket.slug]["node_id"]
        item = items.get(node_id)
        if item is None and ticket.open:
            item = board.add(node_id)
        if item:
            board.set_values(item, board_values(ticket, tickets))


def sync(
    ledger: Path,
    repo: str,
    project: int,
    issue_http: httpx.Client,
    board_http: httpx.Client,
) -> None:
    tickets = read_tickets(ledger)
    owned = sync_issues(ledger, repo, tickets, Issues(issue_http, repo))
    sync_board(tickets, owned, Board(board_http, project))
    print(
        f"loop-board-sync: {sum(t.open for t in tickets.values())} open tickets in sync"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--project", type=int, required=True)
    args = parser.parse_args()
    with (
        client(os.environ["GITHUB_TOKEN"]) as issue_http,
        client(os.environ["LOOP_BOARD_TOKEN"]) as board_http,
    ):
        sync(args.ledger, args.repo, args.project, issue_http, board_http)


if __name__ == "__main__":
    main()
