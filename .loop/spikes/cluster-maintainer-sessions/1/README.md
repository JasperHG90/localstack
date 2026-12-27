---
type: spike
title: Spike cluster-maintainer-sessions/1
description: Does agentgateway 1.8.1 lose a call's messages when a history message has no content, and does a has() test in the rule fix it?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:10:33+00:00'
slug: cluster-maintainer-sessions
n: 1
outcome_written: false
---

# Spike cluster-maintainer-sessions/1

Does agentgateway 1.8.1 lose a call's messages when a history message has no content, and does a has() test in the rule fix it?

The command exited 0:

```
for m in now fixed; do echo "== $m"; uv run -q --with pyyaml python /tmp/claude-1000/s/852205602085/scratchpad/gw-spike/spike.py deployments/applications/services/agentgateway/gateway.yaml $m; done; rm -f g.yaml
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/gw-spike/spike.py`, which the command used
