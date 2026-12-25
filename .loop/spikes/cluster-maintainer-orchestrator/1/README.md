---
type: spike
title: Spike cluster-maintainer-orchestrator/1
description: With a2a-go v2.9.0, does a task started with returnImmediately keep running after the call that started it has ended and been canceled, so that GetTask returns its answer later?
tags:
- spike
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-25T22:02:51+00:00'
slug: cluster-maintainer-orchestrator
n: 1
outcome_written: true
---

# Spike cluster-maintainer-orchestrator/1

With a2a-go v2.9.0, does a task started with returnImmediately keep running after the call that started it has ended and been canceled, so that GetTask returns its answer later?

The command exited 0:

```
export PATH=$PATH:$HOME/.cache/prek/tools/go/1.27.4/bin GOTOOLCHAIN=local; cp /tmp/claude-1000/s/852205602085/scratchpad/spike/later_test.go applications/cluster-maintainer/internal/server/ && cd applications/cluster-maintainer && go test -count=1 -v -run TestLater ./internal/server
```

## Outcome

Yes. SendMessage with ReturnImmediately came back in under a millisecond with the task in state submitted. Its context was then canceled. The task ran on for its 3 seconds, and GetTask returned it as completed with its answer.

This settles the risk: the orchestrator can start a 45-minute check and ask for the result later. The spike used a 3-second task on the in-memory task store that the agents use, so a restart of the maintainer still loses a running check.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/later_test.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike/later_test.go`, which the command used
