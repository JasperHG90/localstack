---
type: spike
title: Spike nomad-log-job-label/10
description: Does Alloy v1.19.2 discovery.file, reading the poller's file-SD output, feed loki.enrich so matched lines carry nomad_job on both legs, unmatched lines pass, and a file rewritten by rename is picked up quickly?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:29:26+00:00'
slug: nomad-log-job-label
n: 10
outcome_written: false
---

# Spike nomad-log-job-label/10

Does Alloy v1.19.2 discovery.file, reading the poller's file-SD output, feed loki.enrich so matched lines carry nomad_job on both legs, unmatched lines pass, and a file rewritten by rename is picked up quickly?

The command exited 1:

```
python3 /tmp/claude-1000/s/982613833943/scratchpad/live/spike10/r_file_enrich.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r_file_enrich.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike10/r_file_enrich.py`, which the command used
- `files/nomad_alloc_targets.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/nomad_alloc_targets.py`, which the command used
