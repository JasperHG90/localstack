---
type: plan
title: 'Plan: onboard-kmctl-ov-sync'
description: Give JasperHG90/kmctl's openviking-sync workflow a Vault role and an ov-sync prefix, and apply both roots.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-05T08:15:39+00:00'
slug: onboard-kmctl-ov-sync
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# onboard-kmctl-ov-sync

Relayed from: none

## Intent

An agent working in `JasperHG90/kmctl` wants a workflow,
`.github/workflows/openviking-sync.yaml`, that syncs kmctl's `docs/` and
`.okf/` into OpenViking. Its Vault login fails today: `vault_ci_callers` in
`deployments/infrastructure/variables.tf` holds only
`kmctl-knowledge-audit` for kmctl. kmctl's `lab` GitHub Environment already
exists.

This ticket follows the `onboard-repo` skill in
`.claude/skills/onboard-repo/SKILL.md`:

1. Adds caller `kmctl-openviking-sync` (repository `JasperHG90/kmctl`, ref
   `refs/heads/main`, environment `lab`, workflow `openviking-sync.yaml`,
   `ov_sync = true`) to `deployments/infrastructure/variables.tf`, and the
   prefix `"JasperHG90/kmctl/"` mapped to
   `viking://user/jasper/resources/projects/kmctl/` to `prefixes` in
   `deployments/applications/services.tf`.
2. Updates both exact lists in `cli/tests/test_lab_auth_action.py`.
3. Applies both roots from saved, checked plans.

A how-to for agents in other repositories is its own ticket,
`onboard-workflow-how-to`.

Outcome: `vault read auth/jwt-github/role/kmctl-openviking-sync` shows the
four bound claims for kmctl.

## Problems

- P1: kmctl's openviking-sync workflow has no Vault role or ov-sync prefix, so its Vault login fails.

## Goals

- G1: kmctl's docs and knowledge reach OpenViking on each push to main.

## Outcomes

### O1: The caller and prefix are in Terraform and the tests
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/variables.tf`, `deployments/applications/services.tf`, `cli/tests/test_lab_auth_action.py`
- checked by: `uv run --directory cli pytest tests/test_lab_auth_action.py -q`
- seen by: nobody

### O2: Both roots are applied and the role exists in Vault
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/variables.tf`, `deployments/applications/services.tf`
- checked by: `vault read auth/jwt-github/role/kmctl-openviking-sync` and `vault read identity/oidc/role/ci-kmctl-openviking-sync`
- seen by: operator

## Could invalidate this plan

- none
