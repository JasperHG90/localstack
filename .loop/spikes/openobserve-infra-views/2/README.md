---
type: spike
title: Spike openobserve-infra-views/2
description: can OpenObserve Enterprise v1.2.0's Infra > Hosts and Databases pages be filled from OTel hostmetrics and postgresql receiver metrics alone, with no traces, eBPF or pg_stat_statements?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:37:31+00:00'
slug: openobserve-infra-views
n: 2
outcome_written: false
---

# Spike openobserve-infra-views/2

can OpenObserve Enterprise v1.2.0's Infra > Hosts and Databases pages be filled from OTel hostmetrics and postgresql receiver metrics alone, with no traces, eBPF or pg_stat_statements?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-r2/r2_infra_pages.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_infra_pages.py`: a copy of `/tmp/claude-1000/spike-infra-r2/r2_infra_pages.py`, which the command used
