---
type: spike
title: Spike loop-board-from-code/1
description: Can a token with only the project scope build a user-owned project from nothing, with board views whose columns are a chosen field?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T09:53:37+00:00'
slug: loop-board-from-code
n: 1
outcome_written: true
---

# Spike loop-board-from-code/1

Can a token with only the project scope build a user-owned project from nothing, with board views whose columns are a chosen field?

The command exited 0:

```
gh run view 52090822070 --repo JasperHG90/localstack --log | sed -E 's/^.*Z //' | grep -E '^(rest |after |graphql view|copied board|probe projects)' | cut -c1-200 | tee /dev/stderr | grep -q "after rest:.*'BOARD_LAYOUT', 'Stage'"
```

## Outcome

Yes. In CI, with the `project`-only token, the probe created a project and its fields, then created board views through REST. Reading them back through GraphQL gave `BOARD_LAYOUT` with the column field `Stage`.

- The path takes the owner's **login**. The numeric id, which the documentation names, returned 404 for every call, and so did the first probe (run 52090277874).
- Both API versions, 2022-11-28 and 2026-03-10, work.
- A view made without `vertical_group_by`, or through GraphQL, gets the built-in Status field as its columns.
- Copying a project keeps a view's columns, but still needs a project someone made by hand.

The probe deleted its two scratch projects and did not change the real board. It did not test replacing a view; `deleteProjectV2View` passes GitHub's schema check only. The first live run after a changed view shows that.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/loop_board_sync.py`: a copy of `/home/vscode/workspace.worktrees/spike-loop-board/scripts/loop_board_sync.py`, which the command used
