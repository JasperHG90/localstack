---
type: spike
title: Spike openobserve-logs/10
description: under 1536 MiB with one day's logs, do OpenObserve's 1 h dashboard peaks level off over 60 opens 60 s apart, or fall back after 10 minutes idle?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:57:47+00:00'
slug: openobserve-logs
n: 10
outcome_written: true
---

# Spike openobserve-logs/10

under 1536 MiB with one day's logs, do OpenObserve's 1 h dashboard peaks level off over 60 opens 60 s apart, or fall back after 10 minutes idle?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-o2-long/r8_long_series.py
```

## Outcome

**The 1 h peaks level off near 650 MiB at 1536 MiB (exit 0).** The load matched spike:openobserve-logs/9 (4.6M invented lines, WAL flushed, a fresh production-env container under 1536m, a 60 lines/s trickle), with no 24 h steps. The run did 60 opens of the 13 panels at 1 h, 60 s apart, then 10 minutes idle, then 10 more opens. All 910 queries returned 200. There was no OOM kill and no restart.
- Highest peak anon per 10 opens: 545, 605, 650, **680** (opens 31-40), 655, **696** (opens 51-60, the highest of the run, 684 MiB under the 1380 bar). Medians: 499, 586, 619, 636, 640, 649. The climb flattens after about 30 opens: opens 51-60 peaked 16 MiB above opens 31-40, inside the 30 MiB test.
- After 10 minutes idle (anon 490 to 595 MiB), the 10 opens peaked at 571 to 649 (max 649, median 634), below the 696 of opens 51-60.
- Anon between opens rose from about 420 to about 600 MiB over the first 30 opens, then held at 570 to 683. The highest memory.current was 953 MiB.
- Peak per open, 1-60: 456 471 474 493 504 486 536 507 523 545 | 590 596 567 577 560 582 572 593 599 605 | 644 611 614 592 609 611 644 627 624 650 | 637 642 680 643 641 620 615 628 623 634 | 629 630 651 655 653 611 639 642 638 641 | 647 632 696 663 647 671 643 636 650 653. Post-idle: 644 632 635 625 632 571 635 649 640 613.
- This settles R5 for repeated 1 h opens: spike 9's linear 5 MiB per open did not continue. Limits: one run of about 82 minutes, local disk not S3, x86, invented data, and another spike's containers shared the host.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r8_long_series.py`: a copy of `/tmp/claude-1000/spike-o2-long/r8_long_series.py`, which the command used
