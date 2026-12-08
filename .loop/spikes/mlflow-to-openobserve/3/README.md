---
type: spike
title: Spike mlflow-to-openobserve/3
description: does object_store 0.14.2's WebIdentity flow (AssumeRoleWithWebIdentity as a POST with query params, HTTPS only) get credentials from SeaweedFS 4.48 STS at https://s3.lab.orangecluster.nl, and do they sign S3 reads?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:01:54+00:00'
slug: mlflow-to-openobserve
n: 3
outcome_written: true
---

# Spike mlflow-to-openobserve/3

does object_store 0.14.2's WebIdentity flow (AssumeRoleWithWebIdentity as a POST with query params, HTTPS only) get credentials from SeaweedFS 4.48 STS at https://s3.lab.orangecluster.nl, and do they sign S3 reads?

The command exited 0:

```
uv run --no-project python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-sts/spike.py
```

## Outcome

A Rust probe built against `object_store =0.14.2` (`AmazonS3Builder::from_env()`, no static keys) exited 0. With `AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_ROLE_ARN=arn:aws:iam::role/local-ov-sync`, `AWS_ROLE_SESSION_NAME`, `AWS_ENDPOINT_URL_STS=https://s3.lab.orangecluster.nl`, `AWS_ENDPOINT=https://s3.lab.orangecluster.nl`, `AWS_BUCKET=ov-sync` and `AWS_REGION=us-east-1`, its AssumeRoleWithWebIdentity (a POST with query parameters, HTTPS forced) succeeded at SeaweedFS 4.48 through the edge route. The temporary credentials signed S3 GETs. A missing key inside `JasperHG90/local/` returned NotFound, while one under `a/x/` and a ListObjectsV2 returned 403 AccessDenied, as the role's policy says they should.
This rules out the HTTPS edge route and object_store's request shape as blockers. It settles the STS half of risk 1, plus reads.
Limits: the token was a Vault identity token (`iss https://vault.lab.orangecluster.nl/v1/identity/oidc`, `aud seaweedfs`), not a Nomad workload identity token. SeaweedFS already accepts Nomad tokens for Tempo over plain http, and the issuer does not depend on the route. Nothing was written, because the role's only bucket, ov-sync, feeds a consumer. LIST went untested because this role may not list. The probe did not run OpenObserve itself, so how v1.2.0 passes empty `ZO_S3_ACCESS_KEY`/`SECRET` to the builder is still unchecked.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/spike.py`, which the command used
- `files/main.rs`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/probe/src/main.rs`, which the command used
- `files/Cargo.toml`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-sts/probe/Cargo.toml`, which the command used
