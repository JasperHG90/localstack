---
type: spike
title: Spike cluster-maintainer-deploy/1
description: Do the three programs and their proxies fit in the RISC-V board's 2 GB while they answer six questions at once?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:31:34+00:00'
slug: cluster-maintainer-deploy
n: 1
outcome_written: true
---

# Spike cluster-maintainer-deploy/1

Do the three programs and their proxies fit in the RISC-V board's 2 GB while they answer six questions at once?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/board/memory.sh
```

## Outcome

They fit with room to spare. While six questions were answered at once, the three programs and their proxies peaked at 28 MiB together (the largest, the diagnostician, at 9 MiB), and the board had 1357 of 1958 MiB available. The images were those of spike:cluster-maintainer-older-kernel/1.

The diagnostician's memory graph was empty. Its library may use up to 256 MiB as the graph grows, which still fits. This settles the memory risk.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/memory.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/memory.sh`, which the command used
- `files/compose.spike.yaml`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/cm/compose.spike.yaml`, which the command used
