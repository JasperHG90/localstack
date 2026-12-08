---
type: spike
title: Spike mlflow-to-openobserve/3
description: does object_store 0.14.2's WebIdentity flow (AssumeRoleWithWebIdentity as a POST with query params, HTTPS only) get credentials from SeaweedFS 4.48 STS at https://s3.lab.orangecluster.nl, and do they sign S3 reads?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:01:36+00:00'
slug: mlflow-to-openobserve
n: 3
outcome_written: false
---

# Spike mlflow-to-openobserve/3

does object_store 0.14.2's WebIdentity flow (AssumeRoleWithWebIdentity as a POST with query params, HTTPS only) get credentials from SeaweedFS 4.48 STS at https://s3.lab.orangecluster.nl, and do they sign S3 reads?

The command exited 0:

```
uv run --no-project python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-sts/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/spike.py`, which the command used
- `files/main.rs`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/probe/src/main.rs`, which the command used
- `files/Cargo.toml`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/probe/Cargo.toml`, which the command used
