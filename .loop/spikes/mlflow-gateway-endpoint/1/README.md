---
type: spike
title: Spike mlflow-gateway-endpoint/1
description: does a narrow mlflow-oidc-auth 11.5.0 patch (honor MLflow's _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN as a Basic password on /gateway/ only) let MLflow 3.18's judge scorer and Detect Issues jobs call a gateway endpoint, while outside requests without the token still get 401?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T14:09:35+00:00'
slug: mlflow-gateway-endpoint
n: 1
outcome_written: false
---

# Spike mlflow-gateway-endpoint/1

does a narrow mlflow-oidc-auth 11.5.0 patch (honor MLflow's _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN as a Basic password on /gateway/ only) let MLflow 3.18's judge scorer and Detect Issues jobs call a gateway endpoint, while outside requests without the token still get 401?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/spike.sh
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-gateway-endpoint 1`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/spike.sh`, which the command used
- `files/oidc-internal-gateway-token.patch`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-gw/oidc-internal-gateway-token.patch`, which the command used
