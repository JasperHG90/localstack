---
type: spike
title: Spike cluster-maintainer-sandbox/1
description: Can a static Go program limit itself with Landlock and a no-exec seccomp filter, on all threads, inside a non-root, read-only, cap-drop=ALL Docker container with the default seccomp profile?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:11:39+00:00'
slug: cluster-maintainer-sandbox
n: 1
outcome_written: false
---

# Spike cluster-maintainer-sandbox/1

Can a static Go program limit itself with Landlock and a no-exec seccomp filter, on all threads, inside a non-root, read-only, cap-drop=ALL Docker container with the default seccomp profile?

The command exited 0:

```
uv run python /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/spike.py`, which the command used
- `files/main.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/main.go`, which the command used
- `files/go.mod`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/go.mod`, which the command used
- `files/go.sum`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-1/src/go.sum`, which the command used
