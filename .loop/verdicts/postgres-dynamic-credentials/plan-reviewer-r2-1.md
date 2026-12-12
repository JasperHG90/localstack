---
type: verdict
title: 'Verdict: postgres-dynamic-credentials plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of postgres-dynamic-credentials: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:40:32+00:00'
slug: postgres-dynamic-credentials
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round-1 findings are settled, and I found no new risk that could break the plan. The per-job policy and JWT role now follow the Redis precedent in `deployments/infrastructure/machine_roles.tf`. The applications-root exception now covers only what the write-only chain forces. That narrower exception rests on the operator's own commit. The ADR 0005 departure now goes into the draft record O5 writes, and ADR 0005 gets a Corrections line pointing to it. The spike evidence from round 1 still covers both listed risks.

## Checked

- Commit `bf52c9663`. The operator authored it. It adds the plan text "The operator chose this exception on 2026-11-19 over keeping every Vault object in infrastructure" and a handoff in `.okf/handoffs/` saying the same thing. The exception the operator chose was larger: it also put the policies and JWT roles in applications. What remains now is a subset of it. Together with the draft decision record the operator accepts on the pull request, that is enough to settle the placement question. The driving agent does not need a `loopctl plan accept` for a choice the operator has already committed. This verdict is not an acceptance on the operator's behalf.
- The Redis precedent. In `machine_roles.tf`, `vault_policy.redis_cache_read` and `vault_jwt_auth_backend_role.redis_cache` loop over `local.redis_cache_consumers` with the same shape O3 needs. The new consumer list is split across the two roots, so the plan adds a test that keeps the two lists equal. Other tests under `cli/tests/` already read files in `deployments/`, so that test is feasible.
- Cross-root ordering. The jobspec names the JWT role by string (`vault { role = ... }`). Infrastructure applies first (rollout step 3), so the role exists before applications registers the job. The Vault policy names `postgres/creds/bifrost` before the mount exists, which Vault allows. Inside applications, the job depends on the database role by reference.
- Problems, Goals and Outcomes match the prose. O3's touches moved to `machine_roles.tf`. O5's touches now include ADR 0005 and the new 0060 record. G2 and O3 name the two lists and the test that keeps them equal. Rollout and rollback now include the round-1 notes.

## Findings

- p1: resolved. The plan narrows the exception to the objects the write-only chain forces. It cites the operator's own committed choice of a larger exception. O5 writes a draft record for the operator to accept.
- p2: resolved. The draft record carries the admin-role membership requirement. ADR 0005 gets a dated Corrections line pointing to it. O5 touches both files.

## Notes

- O3's `needs: O1` is stricter than it has to be. The `developer` policy already grants `sys/policies/acl/*` and `auth/jwt-nomad/role/*`, so O3 does not wait on O1's postgres grants. The only effect is that O3 is ordered after O1, which does no harm, so this is not a finding.
- The eval has no rows yet (`rows.json` is empty). The outcomes' `checked by` lines are where the checks are written.
