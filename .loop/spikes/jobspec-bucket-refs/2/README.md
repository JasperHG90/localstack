---
type: spike
title: Spike jobspec-bucket-refs/2
description: Does state hold a known `bucket` attribute for every aws_s3_bucket.seaweedfs instance, equal to its key, so a reference renders the same string at plan time?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:10:18+00:00'
slug: jobspec-bucket-refs
n: 2
outcome_written: true
---

# Spike jobspec-bucket-refs/2

Does state hold a known `bucket` attribute for every aws_s3_bucket.seaweedfs instance, equal to its key, so a reference renders the same string at plan time?

The command exited 0:

```
eval "$(localstack env 2>/dev/null)" && cd deployments/applications && for k in openobserve registry ov-sync loki openviking-v2; do printf '%s -> ' "$k"; terraform state show -no-color "aws_s3_bucket.seaweedfs[\"$k\"]" | grep -E '^\s+bucket\s+=' ; done
```

## Outcome

State holds `bucket` for all five referenced instances (openobserve, registry, ov-sync, loki, openviking-v2), each equal to its for_each key. `bucket` is also a configured argument (`each.key`), so it is known at plan time even for a new bucket. A reference therefore renders the same string the jobspec hardcodes today, and the nomad_job jobspecs stay byte-identical. Settles risk 1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
