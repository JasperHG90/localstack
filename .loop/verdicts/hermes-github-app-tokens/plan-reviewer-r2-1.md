---
type: verdict
title: 'Verdict: hermes-github-app-tokens plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-github-app-tokens: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:39:28+00:00'
slug: hermes-github-app-tokens
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The round-1 findings are resolved. The outcomes are now ordered, P1 sits on O5, and spikes 6 and 8 settle the token-life risk, with a sidecar refresher replacing the Nomad template. Two problems remain before building. P2 is credited to a support outcome that cannot fix it alone (p4). And the plan does not say how the refresher runs beside the single-process OV proxy sidecar, so either O5's touches are wrong or a dead refresher would go unnoticed (p5).

## Checked

- Round-1 verdict and the r2 placeholder.
- Spikes 5 to 8. I read each README outcome and checked the refresher spike 8 copies. Spike 6 measured the lease: 3600 s, not renewable, and a mount cap revokes the token. Spike 7 was a harness bug that spike 8 replaces. Spike 8 passed: margin held, the file stayed good through outages and the Vault token never leaked. It ran at scaled timings with no Nomad.
- hermes.hcl: the `ov-auth-proxy` sidecar (vault role `hermes`, one python3 entrypoint), the `hermes` task's own `vault { role = "hermes" }` and its env template carrying `pat` and `GH_TOKEN`, and the prestart `config` task writing the PAT into `.env`.
- machine_roles.tf around line 493: the for_each JWT role and policy over `var.vault_openviking_workloads`. A per-entry condition for hermes is feasible.
- config.yaml: env_passthrough and the `github` MCP entry.
- A grep for `default/hermes/github` and `github_secret` outside `.loop`. It finds services.tf:272, hermes.hcl, `.okf/components/terraform-roots.md` (in O6's touches) and generic cli test fixtures.

## Findings

- p1: resolved. O2 is the mount only, and the permission set and mint check moved to O4 after O3.
- p2: resolved. O5 fixes P1.
- p3: resolved by spike 6 (measured) and spike 8 (the refresher design).
- p4: O4 claims `fixes: P2`, but only O5 makes hermes's credential expire and rotate. The fix is to move P2 to O5.
- p5: the refresher's placement in a single-process sidecar is unsettled. Threading it into ov_auth_proxy.py needs that file in touches. Backgrounding it in a shell leaves it unsupervised. A separate prestart sidecar task avoids both.

## Notes

The prose says hermes's own processes 'never see a Vault token'. Today that is false. The `hermes` task has its own `vault { role = "hermes" }` block, with no `env = false`, so VAULT_TOKEN and /secrets/vault_token are visible to it. Once O4 attaches the GitHub policy to the hermes role, the agent can mint tokens from `github/token/hermes` itself. That does not widen permissions past the permission set, so G1 still holds. I raise it so the build and O6's pages do not repeat the claim. The plan should either drop the claim or set `env = false` and accept that the file token stays. The ticket does not need splitting.
