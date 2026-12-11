---
type: spike
title: Spike loki-removal/3
description: Does anything besides Alloy read or write Loki (repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki's own logs over the last 7 days)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:04:17+00:00'
slug: loki-removal
n: 3
outcome_written: false
---

# Spike loki-removal/3

Does anything besides Alloy read or write Loki (repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki's own logs over the last 7 days)?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_readers.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py`, which the command used
