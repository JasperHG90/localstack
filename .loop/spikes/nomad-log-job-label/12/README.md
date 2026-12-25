---
type: spike
title: Spike nomad-log-job-label/12
description: Is there room on each node for a poller task beside Alloy, and how much of Alloy's 128 MB hard limit does it really use (anonymous vs file-backed RSS)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:31:08+00:00'
slug: nomad-log-job-label
n: 12
outcome_written: true
---

# Spike nomad-log-job-label/12

Is there room on each node for a poller task beside Alloy, and how much of Alloy's 128 MB hard limit does it really use (anonymous vs file-backed RSS)?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/alloy_memory.sh
```

## Outcome

Exit 0, read-only.

- **No room for an extra reservation where it matters.** orangepi4a reserves 3.3 of 3.3 GiB and ubuntu 3.2 of 3.2 GiB. A system job that asks for more memory fails to place there, and Alloy would stop shipping those nodes' logs (the trap the comment above Alloy's `resources` records). jetson-orin-nano read 7.2 of 6.9 GiB earlier the same day, and 6.2 here.
- **Memory oversubscription is off**, so `memory_max` is ignored and `memory` is the hard limit.
- **Alloy's real use:** anonymous RSS is 52 to 84 MB per node (jetson highest at 84 MB). The rest of its RSS is file-backed (binary, journal mmaps), 46 to 177 MB, which the kernel can reclaim under the cgroup limit. No Alloy OOM kills.
- **So** a poller task funded from Alloy's own 128 MB (Alloy 112 MB, poller 16 MB) keeps each node's total reservation unchanged and leaves Alloy at least 28 MB above its highest anonymous use. Spike 9 measured the poller at about 16 MB peak RSS, part of it file-backed.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/alloy_memory.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/alloy_memory.sh`, which the command used
