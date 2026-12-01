---
type: spike
title: Spike mlflow-kmctl-traces/3
description: does a jwt-github role with bound_claims_type glob, binding repository JasperHG90/kmctl, environment lab and workflow_ref JasperHG90/kmctl/.github/workflows/knowledge-audit.yml@refs/* with ref free, admit refs/pull/N/merge, refs/heads/main and a branch, and refuse other repositories, workflow files, Environments and crafted workflow_ref lookalikes?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:44:21+00:00'
slug: mlflow-kmctl-traces
n: 3
outcome_written: true
---

# Spike mlflow-kmctl-traces/3

does a jwt-github role with bound_claims_type glob, binding repository JasperHG90/kmctl, environment lab and workflow_ref JasperHG90/kmctl/.github/workflows/knowledge-audit.yml@refs/* with ref free, admit refs/pull/N/merge, refs/heads/main and a branch, and refuse other repositories, workflow files, Environments and crafted workflow_ref lookalikes?

The command exited 0:

```
/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike3.sh
```

## Outcome

Yes, all 17 gates passed on Vault 2.1.0's jwt auth with GitHub-shaped tokens signed by a local key. The role is `bound_claims_type = "glob"`, binding `repository = JasperHG90/kmctl`, `environment = lab` and `workflow_ref = JasperHG90/kmctl/.github/workflows/knowledge-audit.yml@refs/*`, with no `ref` claim. It admits `refs/pull/42/merge`, `refs/heads/main` and `refs/heads/feat/new-audit`. It refuses `JasperHG90/kmctl-fork`, `JasperHG90/kmctlx`, `someone/kmctl`, `other.yml`, `knowledge-audit.yaml`, `sub/knowledge-audit.yml`, Environments `production` and `lab-other`, and three crafted `workflow_ref` values: another repo's ref with kmctl's appended, no `@ref`, and `@main` without `refs/`. A glob without `*` matches exactly, and a glob is anchored at both ends.
The control, today's string-typed role bound on `ref = refs/heads/main`, refuses the PR and branch refs and admits main. That is why ADR 0035 found no exact-match role. Logins on different refs map to ONE Vault entity, because the alias is `user_claim = repository`. MLflow's subject pin (spike 2) therefore holds across runs.
What the glob does not stop: a branch of kmctl whose own `knowledge-audit.yml` was edited still matches, because `workflow_ref` names the file at that branch. Anyone who can push to kmctl can therefore get this role's grant. GitHub gives fork PRs no OIDC token on `pull_request`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike3.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike3.sh`, which the command used
