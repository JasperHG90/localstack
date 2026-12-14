---
type: spike
title: Spike backup-missed-alert/1
description: 'can OpenObserve Enterprise v1.2.0 alert on "no successful backup in 26h": does an SQL alert on a logs stream fire on zero matching rows, and do Nomad''s nomad_nomad_job_summary_complete series for periodic children (Prometheus history, job GC) drive an absent_over_time PromQL alert?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:55:20+00:00'
slug: backup-missed-alert
n: 1
outcome_written: true
---

# Spike backup-missed-alert/1

can OpenObserve Enterprise v1.2.0 alert on "no successful backup in 26h": does an SQL alert on a logs stream fire on zero matching rows, and do Nomad's nomad_nomad_job_summary_complete series for periodic children (Prometheus history, job GC) drive an absent_over_time PromQL alert?

The command exited 0:

```
uv run python /tmp/claude-1000/s/253541290305/scratchpad/spike-bma/spike_missed.py
```

## Outcome

**R1 does not hold: both signals work (exit 0, all checks ok).**
- (a) Local OpenObserve Enterprise v1.2.0, invented `nomad` log rows, period 1560 min: `SELECT _timestamp, body FROM "nomad" WHERE body LIKE '%<marker>%'` with trigger `operator "<", threshold 1` fired on the missing marker (4 evaluations) and stayed `normal` with the marker present. `SELECT count(*) AS n ... HAVING count(*) < 1` with `">=" 1` did the same. Trap: `count(*)` without HAVING always returns one row, so it fired with the marker present too.
- (b) Production, read only: Nomad `/v1/metrics` (no token) exports `nomad_nomad_job_summary_{complete,failed,queued,running,...}` for each periodic child, with `parent_id="backup-s3"` and `periodic_id`. Prometheus holds 54 children over 30d. Each finished child lives about 4.2h until job GC, with complete=1. The 12-10 children sat at complete=0 for about 107h. The metric is not in the remote-write keep list yet. Nomad's `job` label arrives as `exported_job`, so filter on `parent_id`.
- `absent_over_time((nomad_nomad_job_summary_complete{parent_id="X"} > 0)[26h:5m])` in Prometheus: empty on 12-09, 1 on 12-11 and 12-13 for both jobs. In local OpenObserve over JSON-ingested invented series (ZO_INGEST_ALLOWED_UPTO=48), the alert (`promql_condition ">=" 1`) fired for a stale success and for a series that never existed, and stayed quiet for a success 10h old.
- Limits: the SQL alert ran on invented rows, not on the real Alloy `nomad` stream. The PromQL window counts from the last sample >0, which comes about 4h after the run (at GC), so it fires about 30h after a success.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_missed.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma/spike_missed.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma/common.py`, which the command used
