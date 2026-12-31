---
type: spike
title: Spike hermes-ships-an-issue/2
description: 'Can the live Hermes finish a small code change alone: clone, edit, test, commit and push a hermes/ branch from the sandbox in one run?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:08:56+00:00'
slug: hermes-ships-an-issue
n: 2
outcome_written: true
---

# Spike hermes-ships-an-issue/2

Can the live Hermes finish a small code change alone: clone, edit, test, commit and push a hermes/ branch from the sandbox in one run?

The command exited 0:

```
bash /tmp/claude-1000/s/726457985712/scratchpad/shipspike/ship.sh
```

## Outcome

Yes. It settles R2 for a small change. The live Hermes got the task over A2A and, in 88 seconds and one run, cloned localstack, changed `tell_operator`, added a test, ran the test file, committed and pushed `hermes/ship-spike`. The builder read the pushed diff: the fix is right, the test fits the file, and nothing else changed. Hermes reported the three tests that could not run.

What it showed for the design:

- The sandbox has no `terraform`, so 3 of 36 tests in that file failed there. The checks on GitHub have to be the judge, and the run must say what it could not run.
- The commit's author is `Hermes <hermes@localhost>`.

Not covered: a larger change, a task taken from an issue's plan, a run in a profile of its own, opening the pull request, and following it. The A2A call has a limit of 570 seconds. Whether a webhook run has one was not looked at.

The change is commit 4af5a9b3f on the branch `hermes/ship-spike`, which stays until the ticket takes it over.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/ship.sh`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/shipspike/ship.sh`, which the command used
- `files/task.txt`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/shipspike/task.txt`, which the command used
