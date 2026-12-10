---
type: spike
title: Spike openobserve-logs/9
description: under a hard 1536 MiB limit with one day's logs, does OpenObserve Enterprise v1.2.0 hold the 24 h dashboard, two-tab and Logs-page checks and then 15 opens of the 13 log panels at 1 h, 90 s apart, with anon levelling off below 1380 MiB?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T08:13:20+00:00'
slug: openobserve-logs
n: 9
outcome_written: true
---

# Spike openobserve-logs/9

under a hard 1536 MiB limit with one day's logs, does OpenObserve Enterprise v1.2.0 hold the 24 h dashboard, two-tab and Logs-page checks and then 15 opens of the 13 log panels at 1 h, 90 s apart, with anon levelling off below 1380 MiB?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-o2-1536/r7_1536_series.py
```

## Outcome

**24 h holds again at 1536 MiB, but the 1 h series did not clearly level off (exit 1, on the level-off test alone).** Same load as spike:openobserve-logs/8 (4,599,540 invented lines, WAL flushed, fresh production-env container under 1536m, 60 lines/s trickle). Every query in every step returned 200. There was no OOM kill and no restart.
- 24 h, all in the same container: three opens peaked at **1028, 1022 and 1055 MiB** anon. Two tabs peaked at **1237 MiB**, the highest of the run, and 143 MiB under the 1380 bar. The Logs-page search peaked at 936 MiB.
- Then, in the same container, 15 opens of the 13 panels at 1 h, 90 s apart. Peak anon per open: 915 (left over from the 24 h steps), 561, 522, 571, 559, 564, 582, 588, 527, 585, 579, 607, 609, 630, **632**. Anon between opens stayed flat at 397 to 487 MiB.
- The peaks still climb about 5 MiB per open (561 at open 2, 632 at open 15). That is about a tenth of the 55 MiB per open seen at 1024 MiB. Opens 11 to 15 peaked 44 MiB above opens 6 to 10, which fails the 30 MiB level-off test.
- The 24 h half of the risk is settled. The 1 h half is not: the run shows no plateau. If the climb stays linear, the peaks would reach 1380 MiB after about 135 more opens. Limits: one run, about 23 minutes of 1 h opens, local disk not S3, x86, invented data.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r7_1536_series.py`: a copy of `/tmp/claude-1000/spike-o2-1536/r7_1536_series.py`, which the command used
