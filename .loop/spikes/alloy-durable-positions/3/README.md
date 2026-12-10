---
type: spike
title: Spike alloy-durable-positions/3
description: Did the 2026-12-09 Alloy replays that OOM-killed Loki three times lose any lines in Loki (per-minute counts per host and source, 07:30-10:30 UTC)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:41:54+00:00'
slug: alloy-durable-positions
n: 3
outcome_written: true
---

# Spike alloy-durable-positions/3

Did the 2026-12-09 Alloy replays that OOM-killed Loki three times lose any lines in Loki (per-minute counts per host and source, 07:30-10:30 UTC)?

The command exited 1:

```
python3 -I /tmp/claude-1000/spike-adp3/r3.py
```

## Outcome

Exit 1 on 2026-12-10: R3 is real. Per-minute Loki counts for 2026-12-09 07:30-10:30 UTC show every host that logs each minute (journal on jetson and orangepi4a, nomad on firebat, orangepi4a and ubuntu) missing the same 2 of 181 minutes, which matches Loki's OOM restarts during the replay; radxa's nomad stream, which carried most of the replay (1.3 M lines), shows none missing. So the replay did not only restart Loki: about 2 minutes of lines from most hosts are absent from Loki. This does not settle R3; it measures what accepting it costs: one more such replay can lose a couple of minutes of logs in Loki. The plan's alternative (copy the newest positions into the new volume first) avoids it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/spike-adp3/r3.py`, which the command used
