---
type: verdict
title: 'Verdict: hermes-github-app-tokens plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-github-app-tokens: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:24:19+00:00'
slug: hermes-github-app-tokens
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up. The spikes settle the three listed risks: the plugin loads and registers by SHA-256 on Vault 2.0.3, the permission set cannot be widened through `github/token/<set>`, and git and the MCP server can each read a rotating token file. The plan still fails for three reasons. The O2/O3 ordering cannot work as the facts state it (p1). P1 is credited to the wrong outcomes (p2). And the token-life margin that the MCP respawn depends on was never measured (p3).

## Checked

- Spikes 1 to 5: READMEs, run.json, and the stdout of spikes 4 and 5. Spikes 1 and 3 failed for reasons outside the plugin, and spike 4 replaces them. Spike 4 ran arm64 only. The amd64 binary shares the signed SHA256SUMS, which is fine for firebat.
- Inventory: Vault runs on a single server (firebat, `[manager]`), so the plugin binary is needed on one host only.
- `deployments/infrastructure/machine_roles.tf` around line 493: hermes's JWT role is the `for_each` over `var.vault_openviking_workloads`, so a GitHub policy for hermes alone needs a per-key condition there. That is a build detail.
- `deployments/applications/services.tf:272`, where the `github_secret` path is set. A grep for `default/hermes/github` finds `.okf/components/terraform-roots.md`, which O5 touches, and fixtures in the cli tests, which are generic test data.
- Eval: no rows yet.

## Findings

- p1: the O2 and O3 dependency runs both ways. O2 needs installation_id and github/config from O3, and O3 needs O2's mount.
- p2: `fixes: P1` sits on O2 and O3, but only O4 removes the PAT.
- p3: nothing measured the plugin's lease or how soon consul-template re-renders the file. A spike should answer it before max_lifetime_seconds is chosen.

## Notes

The split itself is reasonable once p1 is fixed. Four outcomes share one behaviour, and the ticket does not need splitting further.
