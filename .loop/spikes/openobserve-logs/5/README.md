---
type: spike
title: Spike openobserve-logs/5
description: how many alloc-log lines does the largest node hold, and does replaying that many lines through Alloy v1.19.2's planned OpenObserve leg (fresh timestamps, Alloy's natural read speed) keep OpenObserve Enterprise v1.2.0 under ~900 MiB with a 1024m limit?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:13:31+00:00'
slug: openobserve-logs
n: 5
outcome_written: true
---

# Spike openobserve-logs/5

how many alloc-log lines does the largest node hold, and does replaying that many lines through Alloy v1.19.2's planned OpenObserve leg (fresh timestamps, Alloy's natural read speed) keep OpenObserve Enterprise v1.2.0 under ~900 MiB with a 1024m limit?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-logs-r24/r4_replay.py
```

## Outcome

**R4 is real (exit 1): the replay peaked at 999 MiB, 25 MiB under the 1024m limit.** Measured read-only over ssh: the ubuntu node, first of 5 hosts by Loki's 24 h nomad bytes (451 MB/day; the others 244, 85, 36 and 0.1 MB/day), holds 36 alloc log files in 9 allocations, **631,408 lines, 200 MB**, the largest file 10 MiB (Nomad's rotation cap).
Local docker: 631,408 invented lines (204 MB, 36 files) went to a fresh Alloy v1.19.2 with the planned leg (`otelcol.receiver.loki`, batch `timeout = "5s"`, otlphttp with `stream-name`, retry 15m, queue 1000, o2oi_ token). Alloy read and sent all of them in about 26 s (about 24,000 lines/s) as 316 batches of about 2,000 lines, Alloy's default `send_batch_size`. OpenObserve Enterprise v1.2.0 (1024m, no swap, production env, local disk) found all 631,408 within 53 s. It had **no OOM, no failed send and no error**, but VmHWM reached **999 MiB** (docker stats peaked at 871, VmRSS at 848 in the 5 s samples).
- Limits: one run, one node's volume, no other load at the same time (no steady 53 lines/s, no traces). In production the margin is smaller.
- Alloy had no memory limit here and peaked at 1,092 MiB. The production job caps Alloy at `memory_max = 256`, so on a real node Alloy would probably be OOM-killed or slowed first. That path was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_replay.py`: a copy of `/tmp/claude-1000/spike-logs-r24/r4_replay.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-r24/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r24/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r24/common.py`, which the command used
