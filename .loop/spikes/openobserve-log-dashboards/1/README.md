---
type: spike
title: Spike openobserve-log-dashboards/1
description: with Alloy v1.19.2's real loki.source.journal and alloy.hcl's journal and nomad_alloc relabels sent via otelcol.receiver.loki to OpenObserve Enterprise v1.2.0, which columns land in streams nomad and journal, and which are empty for some rows?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:46:44+00:00'
slug: openobserve-log-dashboards
n: 1
outcome_written: false
---

# Spike openobserve-log-dashboards/1

with Alloy v1.19.2's real loki.source.journal and alloy.hcl's journal and nomad_alloc relabels sent via otelcol.receiver.loki to OpenObserve Enterprise v1.2.0, which columns land in streams nomad and journal, and which are empty for some rows?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/r1_columns.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_columns.py`: a copy of `/tmp/claude-1000/spike-logviews/r1_columns.py`, which the command used
- `files/seed.py`: a copy of `/tmp/claude-1000/spike-logviews/seed.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
