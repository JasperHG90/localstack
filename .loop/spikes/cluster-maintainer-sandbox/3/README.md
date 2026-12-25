---
type: spike
title: Spike cluster-maintainer-sandbox/3
description: After a Go program gives up internet sockets (seccomp allows socket() only for AF_UNIX), does it still answer HTTP on its open TCP listener and reach an allowed HTTPS host through a CONNECT proxy on a Unix socket, with every other way out refused?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T12:25:09+00:00'
slug: cluster-maintainer-sandbox
n: 3
outcome_written: false
---

# Spike cluster-maintainer-sandbox/3

After a Go program gives up internet sockets (seccomp allows socket() only for AF_UNIX), does it still answer HTTP on its open TCP listener and reach an allowed HTTPS host through a CONNECT proxy on a Unix socket, with every other way out refused?

The command exited 0:

```
uv run python /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/spike.py`, which the command used
- `files/main.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/main.go`, which the command used
- `files/go.mod`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/go.mod`, which the command used
- `files/go.sum`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-3/src/go.sum`, which the command used
