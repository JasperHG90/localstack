---
type: spike
title: Spike nomad-log-job-label/7
description: 'Does the recorded evidence back R3''s changed claim: gradual coverage is safe, because an agent restart keeps tasks, recreated containers get job_name, Redis is untouched, and unlabelled lines still ship?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:58:12+00:00'
slug: nomad-log-job-label
n: 7
outcome_written: true
---

# Spike nomad-log-job-label/7

Does the recorded evidence back R3's changed claim: gradual coverage is safe, because an agent restart keeps tasks, recreated containers get job_name, Redis is untouched, and unlabelled lines still ship?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/r3_gradual_check.py /home/vscode/workspace/.loop/spikes/nomad-log-job-label/4/stdout.txt /home/vscode/workspace/.loop/spikes/nomad-log-job-label/2/stdout.txt
```

## Outcome

Exit 0. This re-checks the recorded runs against R3's changed claim (gradual coverage). It ran nothing new on any node. Evidence:

- spike:nomad-log-job-label/4 (live on radxa): a Nomad agent restart with `extra_labels` lost no task (18 before, 18 after). The only container recreated was dash `backend`, whose template uses `change_mode = restart`. Containers recreated after the change carry `com.hashicorp.nomad.job_name`. Redis was not restarted, and the node was restored.
- spike:nomad-log-job-label/2 (local Alloy): lines from containers with no label pass through `loki.enrich` with no `nomad_job` and no delay.

This settles R3 for the changed plan. Running containers gain `nomad_job` only when recreated, and that is the gradual coverage the operator chose. Nothing is lost meanwhile. Limits: one node (podman 4.9.3), one sample.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_gradual_check.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/r3_gradual_check.py`, which the command used
