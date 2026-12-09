---
type: spike
title: Spike openobserve-logs/3
description: does OpenObserve Enterprise v1.2.0 under a 1024m limit survive (no OOM) five senders re-shipping 12h of old journal lines (2.4M) at once, and does it refuse lines older than ZO_INGEST_ALLOWED_UPTO per record in a 200 or as a whole-batch 4xx?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:08:39+00:00'
slug: openobserve-logs
n: 3
outcome_written: false
---

# Spike openobserve-logs/3

does OpenObserve Enterprise v1.2.0 under a 1024m limit survive (no OOM) five senders re-shipping 12h of old journal lines (2.4M) at once, and does it refuse lines older than ZO_INGEST_ALLOWED_UPTO per record in a 200 or as a whole-batch 4xx?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r23/r3_burst.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_burst.py`: a copy of `/tmp/claude-1000/spike-logs-r23/r3_burst.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r23/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r23/common.py`, which the command used
