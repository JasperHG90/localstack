---
type: spike
title: Spike hermes-forage/2
description: How much memory does forage need under gVisor idle, after one search, and with 4 searches and 2 browser pages at once, and how much do the two Hermes sandboxes in the VM use now?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:30:02+00:00'
slug: hermes-forage
n: 2
outcome_written: true
---

# Spike hermes-forage/2

How much memory does forage need under gVisor idle, after one search, and with 4 searches and 2 browser pages at once, and how much do the two Hermes sandboxes in the VM use now?

The command exited 1:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2.py
```

## Outcome

A 2 GB cap is too low for 4 searches and 2 browser pages at once. The kernel killed the container 9 s in, and all six requests failed. The VM's kernel log, read by hand afterwards, says `CONSTRAINT_MEMCG` with usage at the 2 GB limit. Under gVisor the kill takes the whole container, not one browser. The traceback is the probe reading the dead container's cgroup.

Before that: 192 MB idle, a peak of 589 MB during one search, 247 MB 10 s after it.

The two sandboxes used little at that moment: `hermes-runtime` 20 MB (limit 12 GB), `hermes-ship-runtime` 125 MB, or 984 MB with file cache (limit 6 GB). Their peaks with cache were 34 MB and 1,506 MB, but both had started only 29 minutes before, so this says nothing about a busy day. The VM had 19 GB available.

The image takes 3.87 GB on disk (1.11 GB compressed), not 3.

This does not settle risk 2. It rules out a 2 GB cap for this load. What the load needs above 2 GB was not measured, because 2 GB was the spike's own limit. Spike 3 measures smaller loads.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r2.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2.py`, which the command used
