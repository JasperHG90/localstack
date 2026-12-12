---
type: spike
title: Spike alloy-persistent-journal/1
description: On radxa-dragon-q6a, does grafana/alloy:v1.19.2 under a hard 192 MB limit with GOMEMLIMIT=163MiB replay the last hour of the persistent journal (no path, no cursor, max_age 1h) through the job's journal leg with the exporter down, without an OOM kill, and how much anon memory does it peak at?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:24:17+00:00'
slug: alloy-persistent-journal
n: 1
outcome_written: true
---

# Spike alloy-persistent-journal/1

On radxa-dragon-q6a, does grafana/alloy:v1.19.2 under a hard 192 MB limit with GOMEMLIMIT=163MiB replay the last hour of the persistent journal (no path, no cursor, max_age 1h) through the job's journal leg with the exporter down, without an OOM kill, and how much anon memory does it peak at?

The command exited 0:

```
DUR=240 bash /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh
```

## Outcome

**Worst case, exit 0: with OpenObserve unreachable, a first start that replays radxa-dragon-q6a's last hour holds under 192 MB, but with little room to spare.** Run live on radxa, read-only on its journal, in a side container that was removed afterwards. It used the job's image (grafana/alloy:v1.19.2), `--memory 192m --memory-swap 192m`, `GOMEMLIMIT=163MiB`, `loki.source.journal` with no `path`, no cursor and `max_age = "1h"`, and the job's journal leg: relabel, `otelcol.receiver.loki`, batch 5s/2000, otlphttp with retry 15m and queue 1000. The exporter pointed at a closed port, so every replayed line stayed queued in memory.
- It read 87,073 lines in the first 20 s and 100,858 by 240 s. `journalctl --since -1h` counted 93,072 at the start, so Alloy read the whole hour plus the lines that arrived during the run. 90 batches were queued at the end.
- The cgroup's anon memory peaked at **156 MiB** against the 183 MiB limit (192 MB), and Go heap in use reached 150 MiB. There was no OOM kill (`oom_kill` 0, OOMKilled false, 0 restarts).
- Limit: this measured the journal leg alone. The real Alloy also runs the nomad file leg and the traces leg. Live Alloy on radxa uses about 82 MiB anon for everything, about 16 to 30 MiB of which is the runtime's base. So a first start with OpenObserve down could go past the limit. The apply therefore checks that OpenObserve is up first. Spike 2 covers the normal case.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/replay_memory.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh`, which the command used
