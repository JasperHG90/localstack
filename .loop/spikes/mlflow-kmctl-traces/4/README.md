---
type: spike
title: Spike mlflow-kmctl-traces/4
description: can Terraform, as non-admin terraform@mlflow.lab, grant a group EDIT on kmctl-audit before any member signs in, so kmctl's first sign-in carries the grant? (SEED=1 also tries a Terraform-owned seed sign-in that creates the group)
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-02T08:32:02+00:00'
slug: mlflow-kmctl-traces
n: 4
outcome_written: true
---

# Spike mlflow-kmctl-traces/4

can Terraform, as non-admin terraform@mlflow.lab, grant a group EDIT on kmctl-audit before any member signs in, so kmctl's first sign-in carries the grant? (SEED=1 also tries a Terraform-owned seed sign-in that creates the group)

The command exited 1:

```
bash /tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike4.sh; echo '== SEED=1'; SEED=1 bash /tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike4.sh
```

## Outcome

No. MLflow refuses to grant a group that does not exist (`Group with name=vault-workload:kmctl-ci not found`, 404), and only an admin (`POST /groups`, `check_admin_permission`) or a member's first sign-in creates one. Without a seed, 5 gates failed. The non-admin `terraform@mlflow.lab` did create `kmctl-audit`, and kmctl's first sign-in did put it in `vault-workload:kmctl-ci`. The plugin namespaces every `vault-workload` group claim as `vault-workload:<group>`. A token whose groups include neither `developer` nor `admin` cannot sign in (401, the `OIDC_GROUP_NAME` gate).

With `SEED=1`, a Terraform-owned seed sign-in created the group. The grant then worked (201, re-grant 409, PATCH 200) and traces landed. One gate failed: a token with the same claims from another Vault entity got in. That came from the spike, not the plugin. It configured one provider, and with one provider `_bearer_identity` skips the identity check (`auth_middleware.py:196`). Production configures two, so spike 5 reruns with both. The seed is not usable in production anyway: its bind failed (`could not bind its identity`) because Terraform's entity already owns `terraform@mlflow.lab`. With two providers, an unbound user is refused.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike4.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike4.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
