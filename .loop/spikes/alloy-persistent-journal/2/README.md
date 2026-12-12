---
type: spike
title: Spike alloy-persistent-journal/2
description: On radxa-dragon-q6a, with OpenObserve up (a local sink answering 200), how much anon memory does grafana/alloy:v1.19.2 under 192 MB and GOMEMLIMIT=163MiB peak at while replaying the last hour of the persistent journal through the job's journal leg?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:24:20+00:00'
slug: alloy-persistent-journal
n: 2
outcome_written: true
---

# Spike alloy-persistent-journal/2

On radxa-dragon-q6a, with OpenObserve up (a local sink answering 200), how much anon memory does grafana/alloy:v1.19.2 under 192 MB and GOMEMLIMIT=163MiB peak at while replaying the last hour of the persistent journal through the job's journal leg?

The command exited 0:

```
SINK=1 DUR=180 bash /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh
```

## Outcome

**Normal case, exit 0: with OpenObserve up, the replay of radxa-dragon-q6a's last hour peaks at 63 MiB anon for the journal leg, and settles R1 for a first start against a healthy OpenObserve.** This was the same setup as spike 1 (job image, 192 MB hard limit, `GOMEMLIMIT=163MiB`, no `path`, no cursor, `max_age = "1h"`, the job's journal leg), except that the exporter sent to a local sink on the node that answered 200 to every POST.
- It read 82,093 lines in 20 s, about the whole hour (`journalctl --since -1h`: 95,521 at the start), and 100,859 by 180 s. The exporter queue was empty at the end.
- The cgroup's anon memory peaked at **63 MiB**. Go heap in use was 53 MiB at the end. There was no OOM kill and there were 0 restarts.
- Headroom: 63 MiB plus all 84 MiB of the live Alloy's anon memory is 147 MiB, which overcounts because the runtime base is counted twice. That is under the 183 MiB limit, a margin of 36 MiB or more. The old 108 MB limit (103 MiB) would not hold it.
- Flood: about 95,000 lines in 20 s is roughly 48 batches of 2,000. spike:openobserve-logs/7 showed OpenObserve taking a 631,408-line replay.
- Left open: a first start while OpenObserve is down (spike 1). The apply checks that OpenObserve is up first, and the live check reads Alloy's memory and OOM counter on every node right after.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/replay_memory.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh`, which the command used
