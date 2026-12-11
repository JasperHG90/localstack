---
type: spike
title: Spike jobspec-bucket-refs/1
description: Does state hold a known `bucket` attribute for every aws_s3_bucket.seaweedfs instance, equal to its key, so a reference renders the same string at plan time?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:10:15+00:00'
slug: jobspec-bucket-refs
n: 1
outcome_written: true
---

# Spike jobspec-bucket-refs/1

Does state hold a known `bucket` attribute for every aws_s3_bucket.seaweedfs instance, equal to its key, so a reference renders the same string at plan time?

The command exited 1:

```
cd deployments/applications && for k in openobserve registry ov-sync loki openviking-v2; do printf '%s -> ' "$k"; terraform state show -no-color "aws_s3_bucket.seaweedfs[\"$k\"]" | grep -E '^\s+bucket\s+=' ; done
```

## Outcome

Settles nothing: the shell had no Consul token, so `terraform state show` got 403 on `terraform/applications`. Rerun with the session loaded as spike:jobspec-bucket-refs/2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
