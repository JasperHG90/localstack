---
type: spike
title: Spike nomad-log-job-label/7
description: 'Does the recorded evidence back R3''s changed claim: gradual coverage is safe, because an agent restart keeps tasks, recreated containers get job_name, Redis is untouched, and unlabelled lines still ship?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:57:59+00:00'
slug: nomad-log-job-label
n: 7
outcome_written: false
---

# Spike nomad-log-job-label/7

Does the recorded evidence back R3's changed claim: gradual coverage is safe, because an agent restart keeps tasks, recreated containers get job_name, Redis is untouched, and unlabelled lines still ship?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/r3_gradual_check.py /home/vscode/workspace/.loop/spikes/nomad-log-job-label/4/stdout.txt /home/vscode/workspace/.loop/spikes/nomad-log-job-label/2/stdout.txt
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_gradual_check.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/r3_gradual_check.py`, which the command used
