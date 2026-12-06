---
type: plan
title: 'Plan: onboard-eleven-repos-vault'
description: Give eleven of the operator's repositories a Vault role for their openviking-sync workflow, seven with an ov-sync prefix, and apply both roots.
slug: onboard-eleven-repos-vault
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-06T10:16:01+00:00'
---

# onboard-eleven-repos-vault

Relayed from: none

## Intent

The operator wants Vault workload identities for eleven repositories. Each
now has a `lab` GitHub Environment (created before this ticket). None has an
entry in `vault_ci_callers` in `deployments/infrastructure/variables.tf`, so a
workflow there cannot log in to Vault.

This ticket follows `.claude/skills/onboard-repo/SKILL.md` for each repo,
with the workflow `openviking-sync.yaml` on `refs/heads/main` and
environment `lab`, as the operator chose:

1. Adds caller `<repo>-openviking-sync` for openviking_extensions, skills,
   pytest-linemap, arreios, toiminnot, devcontainers, shakedown, embark,
   convert, clx and data-platform-serious-game. All names are already
   lowercase, so the key matches the repository name.
2. Sets `ov_sync = true` for the seven that hold `docs/` or `.okf/`:
   openviking_extensions, pytest-linemap, arreios, shakedown, embark,
   convert, data-platform-serious-game. Each gets the prefix
   `"JasperHG90/<repo>/"` mapped to
   `viking://user/jasper/resources/projects/<repo>/` in `prefixes` in
   `deployments/applications/services.tf`. The other four get a Vault login
   only.
3. Updates both exact lists in `cli/tests/test_lab_auth_action.py`, callers
   in key order.
4. Applies both roots from saved, checked plans.

Adding the caller workflow to each repo is the operator's change, handed
over after the push.

Outcome: `vault read auth/jwt-github/role/<key>` shows the four bound claims
for each of the eleven keys.

## Problems

- P1: Eleven repositories have no Vault role, and seven of them no ov-sync prefix, so their workflows cannot log in to Vault or sync docs.

## Goals

- G1: Each of the eleven repositories' openviking-sync workflow can log in to Vault, and the seven with docs can sync them into OpenViking.

## Outcomes

### O1: The callers and prefixes are in Terraform and the tests
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/variables.tf`, `deployments/applications/services.tf`, `cli/tests/test_lab_auth_action.py`
- checked by: `uv run --directory cli pytest tests/test_lab_auth_action.py -q`
- seen by: nobody

### O2: Both roots are applied and the roles exist in Vault
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/variables.tf`, `deployments/applications/services.tf`
- checked by: `vault read auth/jwt-github/role/<key>` for each key, and `vault read identity/oidc/role/ci-<key>` for the seven ov_sync keys
- seen by: operator

## Could invalidate this plan

- none
