---
type: spike
title: Spike mlflow-gateway-endpoint/1
description: does a narrow mlflow-oidc-auth 11.5.0 patch (honor MLflow's _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN as a Basic password on /gateway/ only) let MLflow 3.18's judge scorer and Detect Issues jobs call a gateway endpoint, while outside requests without the token still get 401?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T14:10:38+00:00'
slug: mlflow-gateway-endpoint
n: 1
outcome_written: true
---

# Spike mlflow-gateway-endpoint/1

does a narrow mlflow-oidc-auth 11.5.0 patch (honor MLflow's _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN as a Basic password on /gateway/ only) let MLflow 3.18's judge scorer and Detect Issues jobs call a gateway endpoint, while outside requests without the token still get 401?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/spike.sh
```

## Outcome

Yes, all 11 gates passed on `ghcr.io/jasperhg90/mlflow:v3.18.0-1` (oidc-auth, SQLite, fake Bifrost upstream). The only difference between the two phases was a 30-line patch to `mlflow_oidc_auth/middleware/auth_middleware.py` (`files/oidc-internal-gateway-token.patch`). On `/gateway/` routes only, it accepts Basic `user:$_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` with `hmac.compare_digest`, the same check MLflow's basic-auth app makes (`mlflow/server/auth/__init__.py:8593`).
MLflow creates that token, and sets the username the jobs send, only for `--app-name basic-auth` (`server/__init__.py:628`). The UI scorer passes `request.authorization.username`, which is None under oidc (`handlers.py:8055`), and Detect Issues passes no user at all. So the server env must supply `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN`, `MLFLOW_TRACKING_USERNAME` (an existing active user, admin here: `mlflow-internal`) and `MLFLOW_TRACKING_PASSWORD` set to the same token. Jobs read these through `read_mlflow_creds` (`genai/utils/gateway_utils.py:113`).
Before the patch, the judge job's gateway call got 401 and wrote a SCORER_ERROR assessment, and Detect Issues on `endpoint_name=bifrost` got 401 and its run FAILED. Neither reached the upstream. After the patch, the judge call got 200 and logged `value: true`, and Detect Issues made 2 calls, both 200, and its run FINISHED. Upstream saw only the endpoint key, never the token.
Outside probes got 401 in both phases: no credential, forged `X-Forwarded-For`/`Forwarded` 127.0.0.1 (a trusted proxy here), a wrong or truncated token in `Authorization` or `X-MLflow-Authorization`, the right token on `/api/2.0/...`, and the right token naming an unknown user. This settles risk 1. The loopback fallback was not needed and was not tested.
Production also needs two config changes. Jobs default to `http://0.0.0.0:5050` (`server/__init__.py:690`), and production's `--allowed-hosts` refuses that Host header. Both phases set `MLFLOW_GATEWAY_URI=http://127.0.0.1:5050` and added `127.0.0.1:5050` to `--allowed-hosts`. Not tested: the live cluster, Postgres stores, a non-admin internal user with a USE grant, and scheduled detection.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/spike.sh`, which the command used
- `files/oidc-internal-gateway-token.patch`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/oidc-internal-gateway-token.patch`, which the command used
