---
type: plan
title: 'Plan: loop-board-sync-reviewer-f2'
description: Deferred hardening from loop-board-sync, reviewer finding f2 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:27:33+00:00'
slug: loop-board-sync-reviewer-f2
status: draft
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-sync-reviewer-f2

Relayed from: loop-board-sync, reviewer finding f2 in review round 1

## Intent

Board.items() does not see archived items, because ProjectV2.items defaults to archivedStates [NOT_ARCHIVED]. If an open ticket's card is archived, every run calls addProjectV2ItemById again, gets the existing id back, and writes all its fields again; if GitHub refuses writes to an archived item, every run fails there and later tickets are not updated. at scripts/loop_board_sync.py:289.

This patch fixes this finding and f3 (`loop-board-sync-reviewer-f3`), with a test for
each. It passed every gate on 2026-12-27, on top of the code that loop-board-sync
commits. loopctl had already deferred both findings, so it was taken out of that ticket.

````diff
diff --git a/cli/tests/test_loop_board_sync.py b/cli/tests/test_loop_board_sync.py
index ad078eb3a..879fe01c9 100644
--- a/cli/tests/test_loop_board_sync.py
+++ b/cli/tests/test_loop_board_sync.py
@@ -60,7 +60,7 @@ class FakeGitHub:
         return issue
 
     def add_item(self, node_id: str) -> dict[str, Any]:
-        item = {"id": f"IT_{node_id}", "content": node_id, "values": {}}
+        item = {"id": f"IT_{node_id}", "content": node_id, "values": {}, "archived": False}
         (self.unlisted if self.lag else self.items).append(item)
         return item
 
@@ -111,6 +111,9 @@ class FakeGitHub:
             return httpx.Response(200, json=issue)
         links = self.links.setdefault(number, set())
         if request.method == "POST":
+            blocker = next(i for i in self.issues if i["id"] == payload["issue_id"])
+            if issue["id"] in self.links.get(blocker["number"], set()):
+                return httpx.Response(422, json={"message": "circular"})
             links.add(payload["issue_id"])
             return httpx.Response(201, json=issue)
         if request.method == "DELETE":
@@ -128,10 +131,12 @@ class FakeGitHub:
         if "fields(" in query:
             project = {"id": "P_1", "fields": {"nodes": [{}, *self.fields.values()]}}
             return httpx.Response(200, json={"data": {"viewer": {"projectV2": project}}})
+        everything = "archivedStates: [ARCHIVED, NOT_ARCHIVED]" in query
+        listed = [i for i in self.items if everything or not i["archived"]]
         start = int(v["after"] or 0)
         end = start + self.page_size
-        nodes = [self._item_node(i) for i in self.items[start:end]]
-        page = {"hasNextPage": end < len(self.items), "endCursor": str(end)}
+        nodes = [self._item_node(i) for i in listed[start:end]]
+        page = {"hasNextPage": end < len(listed), "endCursor": str(end)}
         items = {"nodes": nodes, "pageInfo": page}
         return httpx.Response(200, json={"data": {"node": {"items": items}}})
 
@@ -141,7 +146,12 @@ class FakeGitHub:
             f.lower(): {k: item["values"][f]} if f in item["values"] else None
             for f, k in key.items()
         }
-        return {"id": item["id"], "content": {"id": item["content"]}, **values}
+        return {
+            "id": item["id"],
+            "isArchived": item["archived"],
+            "content": {"id": item["content"]},
+            **values,
+        }
 
     def _mutate(self, name: str, v: dict[str, Any]) -> dict[str, Any]:
         if name == "createProjectV2Field":
@@ -291,6 +301,17 @@ def test_blocked_by_links_match_open_dependencies(lab: Lab) -> None:
     assert lab.github.blockers("next") == set()
 
 
+def test_a_dependency_can_be_reversed(lab: Lab) -> None:
+    lab.ticket("a")
+    lab.ticket("b", depends_on=("a",))
+    lab.sync()
+    lab.ticket("a", depends_on=("b",))
+    lab.ticket("b")
+    lab.sync()
+    assert lab.github.blockers("a") == {lab.github.issue("b")["id"]}
+    assert lab.github.blockers("b") == set()
+
+
 def test_a_blocker_added_by_hand_stays(lab: Lab) -> None:
     lab.ticket("a-stub")
     lab.sync()
@@ -381,6 +402,14 @@ def test_foreign_board_items_are_left_alone(lab: Lab) -> None:
     assert len(lab.github.items) == 2
 
 
+def test_an_archived_item_stays_as_it_is(lab: Lab) -> None:
+    lab.ticket("a-stub")
+    lab.sync()
+    lab.github.items[0]["archived"] = True
+    lab.ticket("a-stub", "planning")
+    assert lab.sync() == []
+
+
 def test_each_token_is_used_only_for_its_own_side(lab: Lab) -> None:
     lab.ticket("base")
     lab.ticket("next", depends_on=("base",))
diff --git a/docs/reference/github-actions.md b/docs/reference/github-actions.md
index 182b84eb3..9602c3647 100644
--- a/docs/reference/github-actions.md
+++ b/docs/reference/github-actions.md
@@ -282,7 +282,8 @@ The Horizon field is computed:
 
 The sync overwrites edits to its issues and fields. It finds its issues by the
 comment on the first line of the body: remove that, and the next run opens a new
-issue. It leaves every other issue and board item alone. A failed call to GitHub
+issue. It leaves every other issue and board item alone, and
+an archived item too. A failed call to GitHub
 fails the run, and the next run picks up where it stopped.
 
 `GITHUB_TOKEN` writes the issues. The secret `LOOP_BOARD_TOKEN` writes the
diff --git a/scripts/loop_board_sync.py b/scripts/loop_board_sync.py
index 4770d2ab7..106dcbc4e 100644
--- a/scripts/loop_board_sync.py
+++ b/scripts/loop_board_sync.py
@@ -56,10 +56,11 @@ PROJECT = """query($number: Int!) { viewer { projectV2(number: $number) {
   } }
 } } }"""
 ITEMS = """query($project: ID!, $after: String) { node(id: $project) { ... on ProjectV2 {
-  items(first: 100, after: $after) {
+  items(first: 100, after: $after, archivedStates: [ARCHIVED, NOT_ARCHIVED]) {
     pageInfo { hasNextPage endCursor }
     nodes {
       id
+      isArchived
       content { ... on Issue { id } }
       stage: fieldValueByName(name: "Stage") {
         ... on ProjectV2ItemFieldSingleSelectValue { name } }
@@ -211,15 +212,19 @@ class Issues:
         if any(issue[key] != value for key, value in wanted.items()):
             self._write("PATCH", f"{self._path}/{issue['number']}", wanted)
 
-    def set_blockers(
-        self, issue: dict[str, Any], wanted: set[int], owned: set[int]
-    ) -> None:
-        path = f"{self._path}/{issue['number']}/dependencies/blocked_by"
-        current = {blocker["id"] for blocker in self._pages(path)}
-        for blocker in sorted(wanted - current):
-            self._write("POST", path, {"issue_id": blocker})
-        for blocker in sorted((current & owned) - wanted):
-            self._write("DELETE", f"{path}/{blocker}")
+    def set_blockers(self, wanted: dict[int, set[int]], owned: set[int]) -> None:
+        """Make the "blocked by" links of each issue number the wanted issue ids."""
+        paths = {n: f"{self._path}/{n}/dependencies/blocked_by" for n in wanted}
+        current = {
+            n: {blocker["id"] for blocker in self._pages(p)} for n, p in paths.items()
+        }
+        # All removals come first, so a reversed dependency is never a cycle on GitHub.
+        for number, path in paths.items():
+            for blocker in sorted((current[number] & owned) - wanted[number]):
+                self._write("DELETE", f"{path}/{blocker}")
+        for number, path in paths.items():
+            for blocker in sorted(wanted[number] - current[number]):
+                self._write("POST", path, {"issue_id": blocker})
 
 
 class Board:
@@ -338,11 +343,14 @@ def sync_issues(
         elif issue:
             reason = "not_planned" if ticket.dropped else "completed"
             issues.update(issue, {"state": "closed", "state_reason": reason})
-    ids = {issue["id"] for issue in owned.values()}
-    for ticket in tickets.values():
-        if ticket.open:
-            blockers = {owned[slug]["id"] for slug in open_blockers(ticket, tickets)}
-            issues.set_blockers(owned[ticket.slug], blockers, ids)
+    blockers = {
+        owned[ticket.slug]["number"]: {
+            owned[slug]["id"] for slug in open_blockers(ticket, tickets)
+        }
+        for ticket in tickets.values()
+        if ticket.open
+    }
+    issues.set_blockers(blockers, {issue["id"] for issue in owned.values()})
     return owned
 
 
@@ -358,7 +366,7 @@ def sync_board(
         item = items.get(node_id)
         if item is None and ticket.open:
             item = board.add(node_id)
-        if item:
+        if item and not item.get("isArchived"):
             board.set_values(item, board_values(ticket, tickets))
 
 
````

## Problems

<!-- One line per problem this ticket fixes: - P1: text. Every problem is
fixed by at least one outcome. -->

- P1: The problem this ticket fixes, in one line.

## Goals

<!-- One line per goal the fixes serve: - G1: text. Every goal is served by
at least one outcome. -->

- G1: What fixing it serves, in one line.

## Outcomes

<!-- One block per outcome: a heading ### O1: what changes, then exactly these
one-line bullets. kind: behaviour (stands alone), support (serves another
outcome) or follow-up. goal: a G id. fixes: a P id. needs: none, or the O ids
it needs first, comma-separated. touches: the paths, CLI verbs or keys it
changes, each in backticks, comma-separated (new: marks a file it creates,
private: a git-ignored file the operator supplies).
checked by: the test or check that shows it. seen by: operator, calling code
or nobody. loopctl plan lint writes these to .loop/plans/SLUG/facts.json. -->

### O1: What changes, in one line
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `loopctl verb`
- checked by: the test that shows it works
- seen by: operator

## Could invalidate this plan

- none
