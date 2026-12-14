---
type: spike
title: Spike backup-missed-alert/1
description: 'can OpenObserve Enterprise v1.2.0 alert on "no successful backup in 26h": does an SQL alert on a logs stream fire on zero matching rows, and do Nomad''s nomad_nomad_job_summary_complete series for periodic children (Prometheus history, job GC) drive an absent_over_time PromQL alert?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:55:01+00:00'
slug: backup-missed-alert
n: 1
outcome_written: false
---

# Spike backup-missed-alert/1

can OpenObserve Enterprise v1.2.0 alert on "no successful backup in 26h": does an SQL alert on a logs stream fire on zero matching rows, and do Nomad's nomad_nomad_job_summary_complete series for periodic children (Prometheus history, job GC) drive an absent_over_time PromQL alert?

The command exited 0:

```
uv run python /tmp/claude-1000/s/253541290305/scratchpad/spike-bma/spike_missed.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_missed.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma/spike_missed.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma/common.py`, which the command used
