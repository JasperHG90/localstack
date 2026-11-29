---
type: verdict
title: 'Verdict: memex-removal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of memex-removal: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-29T18:42:32+00:00'
slug: memex-removal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Round 1. The plan works as written apart from one contract mismatch: the guard-test allowlist leaves out the generated components index, which must keep memex as long as `memex.md` is kept. The plan lists no risks, and the operator has settled data loss (destroy the DB and the volume outright).

## Checked

- The 93 tracked files outside `.loop/` that match `memex` (case-insensitive)
  are all in the O1 to O4 touches or the allowlist. `.okf/components/index.md`,
  `.okf/proposals/index.md` and `.okf/nodes/index.md` are covered by globs or
  are regenerated from pages that are touched. Only the components index
  cannot lose memex: that is p1.
- Applications destroy list (11): it matches `local.roles` / `local.databases`
  in `database.tf` (role, password, database, `memex__vector` extension via the
  `${db}__${ext}` key, `postgres_credentials` keyed off `random_password`) and
  the four memex resources in `secrets.tf` plus `bifrost_virtual_key.memex`.
  `local.nomad_oidc_issuer` has only one reader, the memex substitutions.
- Infrastructure destroy list (7) plus in-place updates: these match `oidc.tf`
  (key, assignment, client, allowed_client_id, and the
  `oidc_provider_client_ids` entry), `identity.tf` (two `app_user` tiers and
  one member entry; `all_app_user_group_ids` goes to `[]`, which `concat` in
  the smoke assignment handles), and `services.tf` (`memex_data`, no
  `prevent_destroy`). The `machine_roles.tf` mention is inside the
  `nomad_acl_policy.deploy` heredoc, as the plan says. The
  `infrastructure/services.tf:766` and `database.tf` mentions are plain `.tf`
  comments, so they cause no diff.
- Apply order (applications first, because of
  `data.vault_identity_oidc_client_creds.memex`) is right, and O2 `needs: O1`
  says so.
- The jobspec comment edits (embark.hcl, dash.hcl, prometheus.hcl) land in
  live `nomad_job` resources, so the re-registrations named in O1/O2 are
  real. No CI workflow builds embark from `Dockerfile.embark`.
- c4-drawio is merged (919203cf). Its new `.drawio` sources do not name memex,
  so the two tickets do not conflict.
- Problems, Goals and Outcomes match the prose. O1 and O2 are behaviours that
  each ship on their own apply. O3 is support and correctly waits on O1, O2
  and O4, because the guard can only pass after everything else is gone.


## Findings

- p1 (test-mismatch, blocking, eval r1): the allowlist leaves out `.okf/components/index.md`, so `kmctl check --fix` (r4) and `test_no_memex.py` (r1) cannot both pass.

## Notes

Left to the build (not findings): whether the Bifrost provider (~0.1.0)
deletes a virtual key cleanly on destroy, and whether `DROP ROLE memex` hits
leftover grants. Both would show up at apply with a manual fallback, and
neither changes the approach.
