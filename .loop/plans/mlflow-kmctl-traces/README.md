---
type: plan
title: 'Plan: mlflow-kmctl-traces'
description: Let kmctl's knowledge audit send its traces to MLflow with a Vault identity token it mints on each run, through a kmctl Vault role that matches any ref, instead of a year-long MLflow access token in a GitHub secret.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:21:00+00:00'
slug: mlflow-kmctl-traces
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-kmctl-traces

Relayed from: none

## Intent

kmctl's knowledge audit (`knowledge-audit.yml` in JasperHG90/kmctl) already
joins the tailnet through lab-auth and exports OpenTelemetry spans when
`OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` are set
(kmctl main b1da427). MLflow at `mlflow.lab.orangecluster.nl` takes OTLP on
`/v1/traces`, but only from a session, an access token or a Vault identity
token. The operator does not want an access token: it expires within a year
and has to be rotated by hand (spike:mlflow-kmctl-traces/1 showed that route
works).

The audit has no Vault login today. Every `jwt-github` role binds one exact
`ref`, and the audit runs on `refs/pull/N/merge`, `refs/heads/main` and PR
branches, so ADR 0035 gave it a tailnet-only join. This ticket gives kmctl a
role that matches any ref, because the role grants only one thing: minting a
one-hour MLflow identity token for a non-admin service account that can write
one experiment.

Change:

- `deployments/infrastructure/variables.tf`: `vault_ci_callers` gains two
  optional fields. `any_ref` (bool) leaves `ref` unbound and binds
  `workflow_ref` as `<repo>/.github/workflows/<file>@refs/*`. `mlflow_user`
  (string) names the MLflow user the caller may mint a token for. Add the
  caller `kmctl-knowledge-audit` (repository `JasperHG90/kmctl`, environment
  `lab`, workflow `knowledge-audit.yml`, `any_ref = true`,
  `mlflow_user = "kmctl-ci@mlflow.lab"`). Its `ref` stays required in the type
  and is ignored when `any_ref` is set, or becomes optional; the implementer
  picks one and the test pins it.
- `deployments/infrastructure/machine_roles.tf`: `github_ci` uses
  `bound_claims_type = "glob"` and drops `ref` for an `any_ref` caller only.
  Every other caller keeps `string` and all four claims. A `vault_policy`
  per `mlflow_user` caller reads only `identity/oidc/token/ci-mlflow-<key>`,
  attached to that caller's role.
- `deployments/infrastructure/oidc.tf`: `vault_identity_oidc_role.ci_mlflow`,
  one per `mlflow_user` caller, key `identity-tokens`, `client_id` the
  existing `local.mlflow_audience`, ttl 3600 (the audit's timeout is 40
  minutes and the header is fixed for the process), template
  `{"email": <mlflow_user>, "groups": ["developer"]}`.
- `cli/tests/test_lab_auth_action.py`: `test_caller_roles_bind_all_four_claims`
  allows the `any_ref` exception and asserts it binds repository, environment
  and the `@refs/*` workflow_ref under `glob`; `test_default_callers` gains the
  caller; a new test pins the identity role's audience, ttl and literal claims
  and the policy's one path.
- MLflow: nothing by hand, and nothing in Terraform. kmctl's first token
  creates the user `kmctl-ci@mlflow.lab` (bearer provisioning, non-admin,
  bound to the kmctl entity's subject). The workflow step creates
  `kmctl-audit` if it is missing, and the creator gets MANAGE on it
  (spike:mlflow-kmctl-traces/5). The operator sees it as an admin.
  Terraform cannot set this up ahead of kmctl (spike:mlflow-kmctl-traces/4):
  its non-admin user can create the experiment, but a group grant needs the
  group to exist, only an admin or a member's first sign-in makes one, and a
  user grant needs the user to exist.
- kmctl, not this repo: pass `vault-role: kmctl-knowledge-audit` to lab-auth,
  add a step that reads `$VAULT_ADDR/v1/identity/oidc/token/ci-mlflow-kmctl-knowledge-audit`
  with curl and masks it. It then looks up `kmctl-audit` with
  `experiments/get-by-name`, creates it on 404, and writes
  `OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<jwt>,x-mlflow-experiment-id=<id>`
  to `$GITHUB_ENV`. Set the variable `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` to
  `https://mlflow.lab.orangecluster.nl/v1/traces`, and unset `VAULT_TOKEN` in
  the agent step as it already unsets the OIDC request variables. The how-to
  carries the step; the operator lands it in kmctl.
- Knowledge and docs: a decision record that partly reverses ADR 0035 for this
  caller; `.okf/components/mlflow.md`; `docs/reference/github-actions.md` (the
  `any_ref` and `mlflow_user` fields and the kmctl caller, and its Bifrost
  steps move out to a how-to, leaving the facts); a how-to for tracing a
  GitHub workflow in MLflow; a how-to for calling Bifrost from a GitHub
  workflow (O3, which the operator asked for alongside: its own problem, it
  ships with this ticket because both how-tos describe the same audit job);
  `docs/how-to/send-traces-to-mlflow.md` links the CI how-to.

It worked when an audit run on a pull request branch logs in to Vault, its
`invoke_agent` trace shows under `kmctl-audit` in MLflow, and the same token
gets 403 on any other experiment.

## Problems

- P1: kmctl's knowledge audit cannot send traces to MLflow without a hand-rotated, year-long access token, because it has no Vault login on non-main refs.
- P2: How to call Bifrost from a GitHub workflow is written as steps inside `docs/reference/github-actions.md`, where a reader at work does not look for them and the how-to skeleton does not hold them.

## Goals

- G1: The audit's traces reach one MLflow experiment with a credential minted per run, and that credential reaches nothing else.
- G2: A repository owner finds how to call Bifrost and how to trace into MLflow from a workflow as two how-tos, side by side.

## Outcomes

### O1: A kmctl Vault role that matches any ref and may mint only a one-hour MLflow token for kmctl-ci
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/variables.tf`, `deployments/infrastructure/machine_roles.tf`, `deployments/infrastructure/oidc.tf`, `cli/tests/test_lab_auth_action.py`, `new:.okf/decisions/`
- checked by: `cli/tests/test_lab_auth_action.py` on the rendered roles, policy and identity role; `terraform plan` lists only the new role, policy and identity role and the usual `null_resource.firewall` replacements; after apply `vault read auth/jwt-github/role/kmctl-knowledge-audit` shows `bound_claims_type` glob and no `ref`
- seen by: calling code

### O2: kmctl's audit traces land in MLflow's kmctl-audit experiment
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/mlflow.md`, `docs/reference/github-actions.md`, `docs/how-to/send-traces-to-mlflow.md`, `new:docs/how-to/trace-a-github-workflow-in-mlflow.md`
- checked by: after apply and the kmctl workflow change, an audit run on a PR branch shows its trace under `kmctl-audit`; the how-to passes `cli/tests/test_how_to_skeleton.py`; the live check also gets 403 with the token on the `bifrost` gateway endpoint
- seen by: operator

### O3: Calling Bifrost from a GitHub workflow is a how-to
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `docs/reference/github-actions.md`, `new:docs/how-to/call-bifrost-from-a-github-workflow.md`
- checked by: the how-to passes `cli/tests/test_how_to_skeleton.py`; `docs/reference/github-actions.md` keeps the kmctl-ci key's facts and links the how-to, with no steps left in it
- seen by: operator

## Could invalidate this plan

- R1: MLflow might refuse a Vault workload token on `/v1/traces`, or let it reach more than one experiment. Settled by spike:mlflow-kmctl-traces/2: on the deployed image, an external service account `kmctl-ci@mlflow.lab` made and granted EDIT before any CI call received kmctl's own `start_tracing()` spans with a Bearer identity token. Other experiments got 403, an expired token 401, the same claims minted by another Vault entity 401 (subject pinned), and token minting, the admin API and self-grants 403. The token can create new experiments (200); this ticket accepts that, since it reaches no one else's.
- R2: A glob role might admit more than kmctl's audit, or miss one of its refs. Settled by spike:mlflow-kmctl-traces/3: it admits `refs/pull/N/merge`, `refs/heads/main` and a branch, and refuses other repositories, workflow files, Environments and crafted `workflow_ref` values. Every ref maps to one Vault entity, which the subject pin in R1 needs. It cannot stop a kmctl branch that edits its own `knowledge-audit.yml`, so anyone who can push to kmctl gets this role's grant. That grant is a one-hour token for one experiment; the decision record states it.
- R5: kmctl's token might be unable to create and find its own experiment, or the subject pin might not hold for a user that bearer provisioning created. Settled by spike:mlflow-kmctl-traces/5, with both live providers configured (with one, the plugin skips the identity check, which is why spike 4's SEED run let a second entity in): first run creates `kmctl-audit` and lands traces, a later run finds it by name, a token with the same claims from another entity gets 401, and someone else's experiment gets 403. Because kmctl-ci creates the experiment it holds MANAGE, so it can grant others on `kmctl-audit`; that reaches no other experiment.
- R3: The fallback, an internal service account with an access token in a GitHub secret, works too (spike:mlflow-kmctl-traces/1). The operator rejected it because the token expires within a year and needs rotating by hand.
