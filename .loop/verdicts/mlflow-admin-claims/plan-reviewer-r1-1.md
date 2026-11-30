---
type: verdict
title: 'Verdict: mlflow-admin-claims plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-admin-claims: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T21:03:11+00:00'
slug: mlflow-admin-claims
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. R1 is settled by
spike:mlflow-admin-claims/1, which ran against the shipped image
(mlflow-oidc-auth 11.5.0). Its stdout confirms all three facts the plan rests on.

## Checked

Checked against the image ghcr.io/jasperhg90/mlflow:v3.18.0-2:

- provider_registry.py:579 defaults admin_source to "none" for any provider not
  named default, and _validate_admin_source accepts "claims". The new key passes
  validation.
- routers/auth.py:1309 calls admin_from_claims(provider, user_groups,
  config.OIDC_ADMIN_GROUP_NAME). The admin list is global, read with get_list
  (comma split, whitespace stripped), so "developer,admin" gives
  ["developer", "admin"].
- Those match the Vault group names exactly: vault_identity_group "developer"
  and "admin" in deployments/infrastructure/identity.tf. The groups scope emits
  identity.entity.groups.names (oidc.tf).
- Leaving vault-workload at none is correct. The mlflow-terraform token carries
  groups ["developer"] (oidc.tf:209), so setting claims on it would make the
  Terraform workload an admin. The bearer path at auth_middleware.py:589 also
  checks admin_from_claims.
- JSON quoting: the key is a literal inside the heredoc with no template
  interpolation. The test helper _providers already strips the {{ }} actions
  and runs json.loads, so a new assertion on admin_source can use it.
- Problems, Goals and Outcomes match the prose: one cause, one behaviour
  outcome, touches cover the jobspec, the test and the component page.

## Findings

None.
