---
type: spike
title: Spike hermes-asks-diagnostician/1
description: Does Hermes 0.23.4's A2A client keep its call on the token sidecar, and which sidecar setting makes it?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:55:58+00:00'
slug: hermes-asks-diagnostician
n: 1
outcome_written: false
---

# Spike hermes-asks-diagnostician/1

Does Hermes 0.23.4's A2A client keep its call on the token sidecar, and which sidecar setting makes it?

The command exited 0:

```
D=$(mktemp -d) && sed 's#file: /secrets/token#file: /tmp/token#' deployments/applications/services/agentgateway/token_proxy.yaml > $D/t.yaml && cd $D && uv run -q --with pyyaml python /tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/spike.py t.yaml /tmp/claude-1000/s/852205602085/scratchpad/hermes-src
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/spike.py`, which the command used
