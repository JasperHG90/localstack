---
type: verdict
title: 'Verdict: mlflow-removal plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-removal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:04:38+00:00'
slug: mlflow-removal
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are fixed, and I found nothing new that could break the plan. A `vault_ci_callers` entry with no `ov_sync` and no `mlflow_user` still makes a working Vault role with only the `default` policy. `localstack-lab-auth-check` already works that way. kmctl's audit keeps its tailnet login and goes on untraced. The new eval row r6 passes on the file as it will look after the build.

## Checked

- p1: ran r1's grep again (`grep -rliI mlflow deployments cli scripts applications docs` with the two oauth2-proxy jobspecs excluded). Every hit is now in O1's touches or is gone with `applications/mlflow/`. The only file left is `docs/how-to/README.md`, which `kmctl check --fix` writes. The repo-wide grep outside those folders now matches O2's touches, plus `ROADMAP.md` in O1. The `.okf/` files O2 does not list are decision records, `log.md`, `index.md`, and passing history in `minio.md`, `practices/` and `prototypes/`. None of them claims that MLflow runs now. The oauth2-proxy exclusion follows the rule that editing a jobspec comment re-registers the job, and r1 now carries `--exclude` for both files.
- p2, Vault side: `vault_jwt_auth_backend_role.github_ci` (machine_roles.tf) does `for_each` over every caller. Its `token_policies` is `concat(["default"], ov_sync ? ... : [], mlflow_user != null ? ... : [])`, so an entry with neither flag gets `["default"]`, the same as `localstack-lab-auth-check`. `ci_mlflow` in oidc.tf and `vault_policy.ci_mlflow` filter on `mlflow_user != null` and get deleted along with the attribute. The `any_ref` glob binding does not depend on `mlflow_user`. The type validation checks only ref against any_ref.
- p2, kmctl side: read `knowledge-audit.yml` through `gh api`. The audit job calls lab-auth with `vault-role: kmctl-knowledge-audit`, so the role has to exist or the login step fails. That matches the plan. "Get an MLflow token" has `continue-on-error: true` and writes `GITHUB_ENV` last, so once the role is gone the audit runs untraced instead of failing.
- r6: ran its Python on a copy of `variables.tf` with the `mlflow_user` line deleted. It exits 0. After `terraform fmt`, `any_ref     = true` keeps its alignment, because `environment` is still the longest key.
- The front-matter description now matches the chosen order.

## Findings

- p1: resolved. The touches lists now include `cli/tests/api/test_haproxy.py`, both consul capture fixtures, `.okf/components/seaweedfs.md` and `gcs-backups.md`. The two oauth2-proxy jobspecs stay unedited on purpose, and r1 excludes them.
- p2: resolved. The kmctl-knowledge-audit entry stays without `mlflow_user`. The Vault role still works with the default policy, and the kmctl workflow degrades instead of failing. r6 checks the entry.

## Notes

- G1 says nothing of MLflow is left in the repo, but `assets/localstack-architecture.drawio` and `assets/stack.excalidraw` still name MLflow, and r1 does not cover `assets/`. The memex removal (2a5d4c907) updated `assets/`, so the builder may want to do the same here. A stale diagram cannot break the plan.
- The `variables.tf` comment above the kmctl entry ("Its role grants only a one-hour MLflow token") and the variable's description both mention mlflow. r1 forces the build to rewrite both. The new comment should say the role now grants only the tailnet and Vault login.
- Round 1's notes still apply: the SeaweedFS non-empty bucket delete, the destroy provisioner (remove the block outright), and the MLflow data left in GCS and pg_dumpall archives.
