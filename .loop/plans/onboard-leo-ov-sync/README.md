---
type: plan
title: 'Plan: onboard-leo-ov-sync'
description: Give JasperHG90/Leo's openviking-sync workflow a Vault role and an ov-sync prefix, and apply both roots.
slug: onboard-leo-ov-sync
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:23:45+00:00'
---

# onboard-leo-ov-sync

Relayed from: none

## Intent

`JasperHG90/Leo` has a `lab` Environment and a
`.github/workflows/openviking-sync.yaml` that syncs its `docs/` and `.okf/`.
Its runs fail with `Vault refused role`, because `vault_ci_callers` in
`deployments/infrastructure/variables.tf` has no entry for it.

This ticket follows `.claude/skills/onboard-repo/SKILL.md`:

1. Adds caller `leo-openviking-sync` (repository `JasperHG90/Leo`, ref
   `refs/heads/main`, environment `lab`, workflow `openviking-sync.yaml`,
   `ov_sync = true`). The key is lowercase although the repository is
   `Leo`: Vault lowercases policy names, so a capital in the key would leave
   `ci-ov-sync-<key>` different from Terraform on every plan. The
   `repository` claim keeps GitHub's exact case.
2. Maps the prefix `"JasperHG90/Leo/"` to
   `viking://user/jasper/resources/projects/leo/` in `prefixes` in
   `deployments/applications/services.tf`. It does not overlap
   `viking://user/jasper/resources/leo/`, which leo-consumer writes.
3. Updates both exact lists in `cli/tests/test_lab_auth_action.py`.
4. Applies both roots from saved, checked plans.

Leo's workflow asks for `vault-role: Leo-openviking-sync`; changing it to
`leo-openviking-sync` and re-pinning is Leo's change, handed to the operator.

Outcome: `vault read auth/jwt-github/role/leo-openviking-sync` shows the four
bound claims for `JasperHG90/Leo`.

## Problems

- P1: Leo's openviking-sync workflow has no Vault role or ov-sync prefix, so its Vault login fails.

## Goals

- G1: Leo's docs and knowledge reach OpenViking on each push to main.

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
- checked by: `vault read auth/jwt-github/role/leo-openviking-sync` and `vault read identity/oidc/role/ci-leo-openviking-sync`
- seen by: operator

## Could invalidate this plan

- none
