---
type: spike
title: Spike openobserve-logs/3
description: does OpenObserve Enterprise v1.2.0 under a 1024m limit survive (no OOM) five senders re-shipping 12h of old journal lines (2.4M) at once, and does it refuse lines older than ZO_INGEST_ALLOWED_UPTO per record in a 200 or as a whole-batch 4xx?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:09:12+00:00'
slug: openobserve-logs
n: 3
outcome_written: true
---

# Spike openobserve-logs/3

does OpenObserve Enterprise v1.2.0 under a 1024m limit survive (no OOM) five senders re-shipping 12h of old journal lines (2.4M) at once, and does it refuse lines older than ZO_INGEST_ALLOWED_UPTO per record in a 200 or as a whole-batch 4xx?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r23/r3_burst.py
```

## Outcome

**No OOM, but the margin is thin, and old lines are dropped (exit 0 on the OOM test).** Five senders at once sent 2.4M invented journal lines spanning the last 12 h, oldest first, in 600 batches of 4,000 lines (about 1.4 MB each), 850 MB of JSON in about 7 s. OpenObserve Enterprise v1.2.0 ran with 1024m and no swap, OpenFGA and the production env (local disk).
- No OOM kill, 0 restarts, healthz 200. Peak RSS (VmHWM) reached **920 MiB**, about 100 MiB under the limit. docker stats peaked at 648 MiB, and VmRSS was still 710 MiB 30 s after the burst. 5 requests got **503 `MemoryTableOverflowError`**, and their retries succeeded.
- The default `ZO_INGEST_ALLOWED_UPTO` in v1.2.0 is **5 hours**. Older lines are refused **one record at a time inside an HTTP 200**: `{"status":[{"name":"journal","successful":N,"failed":M,"error":"Too old data, only last 5 hours data can be ingested. Data discarded..."}]}`. No batch got a 4xx. A sender that only checks the status code counts this as delivered and does not retry, so the lines are lost silently: 1,400,186 of 2.4M (58%) refused, and a search found exactly the 999,814 accepted, the oldest 5.01 h old.
- R3 is half real. The OOM part did not happen in this run. The old-line refusal is real and breaks the first day's 1% count comparison unless `ZO_INGEST_ALLOWED_UPTO` is raised or the backfill is limited to 5 h. Limits: one run, a sender far faster than Alloy on the nodes, no S3 uploads.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_burst.py`: a copy of `/tmp/claude-1000/spike-logs-r23/r3_burst.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r23/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r23/common.py`, which the command used
