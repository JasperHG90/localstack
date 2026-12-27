---
type: verdict
title: 'Verdict: loop-board-from-code reviewer round 1'
description: 'reviewer verdict for round 1 of loop-board-from-code: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T10:05:35+00:00'
slug: loop-board-from-code
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The sync does what the plan says. The first run after the merge should find the existing board, and a lost or changed board comes back from one workflow run. Two small fixes remain, one stronger test case and two sentences in the reference. Neither needs another review.

## Checked

- Gates: I re-ran `gate_stamp`. It is green on fingerprint b306d455: `pre_commit`, `cli_tests` and r1 to r9.
- Tests: I ran ten mutations of the script in a scratch copy. Nine turned tests red: ignoring `closed`, matching part of a title, dropping `vertical_group_by`, using the numeric id, touching views of any name, not deleting, deleting good views, always creating, and deleting before creating. Removing the layout check stayed green (f1).
- Live evidence: run 52091518149 passed. I compared its script at d0024bee with this tree. The project lookup, both view calls and the read-back are the same. The changed part is which views `ensure_views` creates and deletes, plus moving the POST into `_create_view`. The probe found its project by title again on each read (number 7 every time).
- Second board: the title in the workflow equals the one the loop-board-sync spike recorded for project 3. Runs are serialized by the concurrency group. A second board appears only if the title no longer matches an open project, so by renaming, closing or deleting it (f2).
- Deleting the operator's things: the only delete is of a view named exactly Kanban or Roadmap in the matched project, with the wrong columns or layout. The plan asks for that.
- Half-finished run: a project without fields, fields without views, and a new view beside an undeleted old one are each picked up by the next run. The last case has its own test.
- Hourly rebuild: the check reads only the layout and the first column field. Both read back right in the live run after a create and after a repair. Swimlanes, filters and sorting are not compared, so they cannot start a rebuild. The live run did not show a write-free sync directly; that follows from the read-back and the r6 test.
- r10, by judgment: passes. I read the how-to and the reference against the code. No step asks for a project or a click in one, and the page says to run Step 3 for a closed or deleted board. What the reference says about a missing project, changed views and other views is true, though short on the points in f2.

## Findings

- f1: `_columns` returns None for a view that is not a board, and that comparison is what catches a view switched to a table. The test's table view has no column field, so the `not fields` half catches it instead. I did not establish whether GitHub keeps the column field after such a switch. If it does, only the untested half works. Add a table case whose column is the right field, `VIEWS[name]`.
- f2: "is made again" leaves out that the old view is deleted, along with a filter or sort the operator saved on it. The page also does not warn that a renamed project is no longer found, so the next run builds a second one. Say both.

## Notes

- `gh` here lacks the `read:project` scope, so I could not read the live board's title or views myself.
- A single-select option removed from Stage or Horizon still stops the run with "has no option". The fields' handling is unchanged by this ticket and the plan says "as today".
- A rebuilt board holds open tickets only, which is what the how-to promises.
- One line of the how-to (28) and one of the script's docstring run past 80 characters.
