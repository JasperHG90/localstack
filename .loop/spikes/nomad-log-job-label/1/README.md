---
type: spike
title: Spike nomad-log-job-label/1
description: does Alloy v1.19.2 loki.source.file key positions by path plus labels, so adding a nomad_job label replays every file from the top, and does a target that drops out of discovery and returns with the same labels resume or replay?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:35:42+00:00'
slug: nomad-log-job-label
n: 1
outcome_written: false
---

# Spike nomad-log-job-label/1

does Alloy v1.19.2 loki.source.file key positions by path plus labels, so adding a nomad_job label replays every file from the top, and does a target that drops out of discovery and returns with the same labels resume or replay?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r2/r2_label_rekey.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_label_rekey.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r2/r2_label_rekey.py`, which the command used
