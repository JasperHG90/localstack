---
type: spike
title: Spike hermes-forage/1
description: Does Chromium in forage's image 1.4.5 run under gVisor with all capabilities dropped and Docker's default /dev/shm, for a search and a browser-rendered page?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:29:59+00:00'
slug: hermes-forage
n: 1
outcome_written: true
---

# Spike hermes-forage/1

Does Chromium in forage's image 1.4.5 run under gVisor with all capabilities dropped and Docker's default /dev/shm, for a search and a browser-rendered page?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r1.py
```

## Outcome

Yes, Chromium runs. Under runsc, with every capability dropped, none added and no-new-privileges, forage 1.4.5 answered a Google search in the headful browser (5 results, 22.2 s) and rendered a page whose text exists only after its JavaScript ran (1.7 s).

Chromium needs no capability and no shared memory setting here: Docker's default 64 MB `/dev/shm` was enough, and the browser processes carried `--no-sandbox` and `--disable-dev-shm-usage`. So Chromium's own sandbox is off, and gVisor is the isolation.

This settles risk 1. Limits: one search and two pages, as root in the container with a writable root file system, `--init` on and a pids limit of 1024. A read-only root and another user were not tried. 6 of the 10 Google results came back without a URL, which spike 4 looks at.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r1.py`, which the command used
