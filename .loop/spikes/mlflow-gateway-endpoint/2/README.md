---
type: spike
title: Spike mlflow-gateway-endpoint/2
description: can the Terraform-provisioned non-admin MLflow user (terraform@mlflow.lab, bearer-provisioned) both create the bifrost gateway endpoint over REST and be the internal identity MLflow 3.18's judge and Detect Issues jobs use on the patched mlflow-oidc-auth, and what happens before that user exists?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T14:16:43+00:00'
slug: mlflow-gateway-endpoint
n: 2
outcome_written: true
---

# Spike mlflow-gateway-endpoint/2

can the Terraform-provisioned non-admin MLflow user (terraform@mlflow.lab, bearer-provisioned) both create the bifrost gateway endpoint over REST and be the internal identity MLflow 3.18's judge and Detect Issues jobs use on the patched mlflow-oidc-auth, and what happens before that user exists?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw2/spike.sh
```

## Outcome

Yes, all 12 gates passed on `ghcr.io/jasperhg90/mlflow:v3.18.0-1` with spike 1's patch, SQLite and a fake upstream. One server ran with `MLFLOW_TRACKING_USERNAME=terraform@mlflow.lab` and the token set from start. A Terraform-style bearer (literal claims, `developer`) provisioned `terraform@mlflow.lab` as non-admin and created secret, model definition and endpoint `bifrost`. The creator gets MANAGE (`can_use` true). Then admin alice's UI judge got a 200 and `value: true`, and Detect Issues made 2 calls, both 200, with the run FINISHED. The upstream saw only `ollama/deepseek-v4.1-flash` and the endpoint key, never the token. This settles risk 2.
USE matters. The plugin's `/gateway/` validator calls `can_use_gateway_endpoint` (`fastapi_permission_middleware.py:183`) for the job identity like any other user. A judge on an alice-made endpoint `pre` got 403 and a SCORER_ERROR, so an endpoint made in the UI does not work for jobs without a grant to the internal user.
Before the user exists, the patch returns it, but the middleware denies it as `unknown_user`. The gateway answers 401, the judge job still reports SUCCEEDED with a SCORER_ERROR assessment, and Detect Issues FAILS. Nothing crashes, and it works once the user is provisioned, with no restart.
Lists: alice's ajax and REST `endpoints/list` show `bifrost`. Developer bob (bearer-provisioned) sees `[]`, has NO_PERMISSIONS on `bifrost`, and gets 403 calling it. Not fixed here: a group or user grant would be needed. All 7 outside probes stay 401. Not tested: Postgres, the live cluster, or bob starting a judge himself.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw2/spike.sh`, which the command used
- `files/oidc-internal-gateway-token.patch`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw2/oidc-internal-gateway-token.patch`, which the command used
