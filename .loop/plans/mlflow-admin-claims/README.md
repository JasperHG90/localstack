---
type: plan
title: 'Plan: mlflow-admin-claims'
description: Let Vault sign-ins with the developer or admin group become MLflow admins by marking the vault provider admin_source claims.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T20:59:34+00:00'
slug: mlflow-admin-claims
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-admin-claims

Relayed from: mlflow-gateway-endpoint, whose spikes seeded the admin user directly and so never exercised admin from claims.

## Intent

The operator signs in to MLflow through Vault and is refused when adding a
gateway provider, and cannot see the Terraform-made `bifrost` endpoint, which
only admins and its creator see. mlflow-oidc-auth 11.5.0 grants admin from
group claims only for a provider whose `admin_source` is `claims`, and
defaults every provider not named `default` to `none`
(`provider_registry.py:579` in the plugin). Our browser provider is named
`vault`, so no sign-in becomes admin whatever `OIDC_ADMIN_GROUP_NAME` says.

Change: set `"admin_source": "claims"` on the `vault` provider in the
`AUTH_PROVIDERS` file that `deployments/applications/services/mlflow.hcl`
renders; leave `vault-workload` at its default `none`, so a workload token
never confers admin. A test in `cli/tests/test_mlflow_tracing.py` pins both.

It worked when, after apply and a fresh sign-in, the operator can add a
provider and sees `bifrost` in the judge form.

## Problems

- P1: No Vault sign-in becomes an MLflow admin, because the plugin's per-provider admin_source defaults to none for our named provider.

## Goals

- G1: Members of the developer and admin Vault groups are MLflow admins.

## Outcomes

### O1: The vault provider grants admin from group claims, and the workload provider never does
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/mlflow.hcl`, `cli/tests/test_mlflow_tracing.py`, `.okf/components/mlflow.md`
- checked by: a test in `cli/tests/test_mlflow_tracing.py` that the vault provider has admin_source claims and vault-workload does not, and after apply a fresh sign-in that can add a provider
- seen by: operator

## Could invalidate this plan

- R1: An existing user record made while admin_source was none might keep is_admin false after the change. Settled by spike:mlflow-admin-claims/1: every sign-in calls create_user with is_admin from the claims, and create_user updates an existing row, so a fresh sign-in makes the operator an admin.
