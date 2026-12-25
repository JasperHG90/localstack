---
type: spike
title: Spike mlflow-kmctl-traces/5
description: with both live auth providers configured, can kmctl's audit create and own its kmctl-audit experiment on its first run with a Vault identity token, find it again on later runs, and land its traces, with the token pinned to the kmctl entity and reaching nothing else?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-02T08:32:03+00:00'
slug: mlflow-kmctl-traces
n: 5
outcome_written: true
---

# Spike mlflow-kmctl-traces/5

with both live auth providers configured, can kmctl's audit create and own its kmctl-audit experiment on its first run with a Vault identity token, find it again on later runs, and land its traces, with the token pinned to the kmctl entity and reaching nothing else?

The command exited 0:

```
bash /tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike5.sh
```

## Outcome

Yes, all 10 gates passed on `ghcr.io/jasperhg90/mlflow:v3.18.0-2`, with both live providers configured (`vault` interactive, `vault-workload`). kmctl's first run, with a Vault identity token from a role whose claims are `{"email": "kmctl-ci@mlflow.lab", "groups": ["developer"]}`, got 404 from curl on `experiments/get-by-name?experiment_name=kmctl-audit`. It then created the experiment (200) and landed `start_tracing()` spans there, 3 traces in all. That request created the user `kmctl-ci@mlflow.lab`: non-admin, groups `vault-workload:developer` only, bound to the kmctl entity. A later run, after a new login, found the same experiment by name and exported. A token with the same claims from another Vault entity got 401 ("already belongs to another identity"). The CI token got 403 on: reading someone else's experiment, granting itself on it, minting tokens, and the admin API. Another `vault-workload` developer got 403 reading `kmctl-audit`. As the creator, kmctl-ci holds MANAGE on `kmctl-audit` and can grant others on it (200). No admin, Terraform step or group is needed.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike5.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike5.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
