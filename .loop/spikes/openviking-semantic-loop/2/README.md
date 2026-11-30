---
type: spike
title: Spike openviking-semantic-loop/2
description: in OpenViking 0.5.6, where are paid VLM results lost to a lock miss, and does a 30 s bounded wait on the timeout-0 sidecar locks (abstract_overview.py:581, :852) apply as a patch to the v0.5.6-1 image and keep them?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:43:05+00:00'
slug: openviking-semantic-loop
n: 2
outcome_written: false
---

# Spike openviking-semantic-loop/2

in OpenViking 0.5.6, where are paid VLM results lost to a lock miss, and does a 30 s bounded wait on the timeout-0 sidecar locks (abstract_overview.py:581, :852) apply as a patch to the v0.5.6-1 image and keep them?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/apply_patch_spike.sh
```

## Outcome

Not written yet: `loopctl plan spike-note openviking-semantic-loop 2`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/apply_patch_spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/apply_patch_spike.sh`, which the command used
- `files/check_patch.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/check_patch.py`, which the command used
- `files/keep-paid-results.patch`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov2/keep-paid-results.patch`, which the command used
