---
type: spike
title: Spike loop-board-own-repo/1
description: Does GitHub give a called workflow its own repository and commit, so that it can check out its own script?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:29:13+00:00'
slug: loop-board-own-repo
n: 1
outcome_written: true
---

# Spike loop-board-own-repo/1

Does GitHub give a called workflow its own repository and commit, so that it can check out its own script?

The command exited 0:

```
gh api repos/github/docs/contents/content/actions/reference/workflows-and-actions/contexts.md -H 'Accept: application/vnd.github.raw' > contexts.md && grep -n 'job.workflow_sha` |' contexts.md && grep -n 'job.workflow_repository` |' contexts.md && grep -n 'check out its own source code' contexts.md
```

## Outcome

GitHub's contexts reference documents both properties and shows a reusable workflow that checks out its own source with them. That settles the risk on paper. The dispatched run in O1 proves it live. They do not exist on GitHub Enterprise Server, which this repository does not use.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
