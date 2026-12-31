---
type: spike
title: Spike loop-board-own-repo/1
description: Does GitHub give a called workflow its own repository and commit, so that it can check out its own script?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:28:33+00:00'
slug: loop-board-own-repo
n: 1
outcome_written: false
---

# Spike loop-board-own-repo/1

Does GitHub give a called workflow its own repository and commit, so that it can check out its own script?

The command exited 0:

```
gh api repos/github/docs/contents/content/actions/reference/workflows-and-actions/contexts.md -H 'Accept: application/vnd.github.raw' > contexts.md && grep -n 'job.workflow_sha` |' contexts.md && grep -n 'job.workflow_repository` |' contexts.md && grep -n 'check out its own source code' contexts.md
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
