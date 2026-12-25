---
type: verdict
title: 'Verdict: postgres-dynamic-credentials reviewer round 2'
description: 'reviewer verdict for round 2 of postgres-dynamic-credentials: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T20:12:17+00:00'
slug: postgres-dynamic-credentials
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This was a narrow round, and f2, f3 and f4 are fixed. f1, which was cleared by judgement, is fixed too: r3 now runs three tests, and one of them fails if bifrost leaves the owner set. The new rollback fallback would work, but it is a rough tool. Applying from the parent commit rolls back every later Bifrost change, and it silently replaces the password set in steps 1 and 2. I raise this as f5, a non-blocking docs finding, so the label is fix.

## Checked

- Gates: I ran `gate_stamp postgres-dynamic-credentials`. It came back green, fingerprint 7be41e990fc2. pre_commit exit 0 and cli_tests exit 0. Rows r1 to r6 passed with 7, 2, 3, 4, 5 and 3 tests. r3 went from 2 tests to 3.
- f1: `test_static_bifrost_is_a_dynamic_owner` asserts `"bifrost" in set(_consumers().values())` and matches `-k static`. If bifrost leaves the consumer map, or its owner changes, the test fails. That is what r3's fails_when asks for.
- f2: I read the new step 3 and traced what a targeted apply from the parent commit does. On main before the cutover, `nomad_job.bifrost` sets `bifrost_db_secret = vault_kv_secret_v2.bifrost_db_credentials.path`. That resource reads `postgresql_role.role["bifrost"].name` and `random_password.password["bifrost"].result`. So `-target=nomad_job.bifrost` creates a new random password, updates role bifrost to LOGIN with that password, and recreates `default/bifrost/db` with it. Then it registers a jobspec under the default `vault {}` role, which can read `default/bifrost/*`.
  - Updating role bifrost revokes only the memberships bifrost itself holds. The admin's admin-option grant on bifrost and the minted users' memberships survive.
  - With -target, Terraform does not destroy the engine resources the old config lacks.
  - The fallback therefore restores a working KV-reading job, and the version shelf life from f2 is answered. The remaining rough edges are f5.
  - "The ticket's merge commit" is correct: loop tickets land as `Merge loop/...` commits on main.
- f3: The page now says "Five families" and has a `postgres-<job>` row. I checked the claim about the test against the test file. `test_jwt_role_is_bound_to_exactly_one_job_and_keeps_nomad_workloads` asserts both policies, `token_period = 1800` and `token_explicit_max_ttl = 0`. `test_jwt_role_claim_mappings_mirror_the_shared_role` compares claim_mappings with `redis_cache`. All three listed rules are checked. Only the claim_mappings check is literally a comparison with redis-cache, but the sentence is close enough.
- f4: The ADR 0060 Decision bullets now wrap under 80 characters. The lines in postgres.md that are still over 80 are link-only lines and one shell command, and none of those can be wrapped.

## Findings

- f1 resolved: the new test is in `cli/tests/test_postgres_dynamic_credentials.py` and runs under r3.
- f2 resolved: postgres.md step 3 now covers the case where version 26 is gone.
- f3 resolved: workload-identity-chain.md has the fifth family, and it says accurately what the test checks.
- f4 resolved: the lines are rewrapped.
- f5 (docs, non-blocking): the fallback applies the whole Bifrost jobspec from the parent commit, so it rolls back every later Bifrost change. That includes any `bifrost_version` bump, which could leave an older Bifrost on a config store a newer one has migrated. Its dependencies also give role bifrost and the KV entry a new random password, so steps 1 and 2 are silently replaced on that path. Suggest this instead: on a branch from current main, `git revert -m 1` the ticket's merge, apply `-target=nomad_job.bifrost` from that tree, and say that this path makes steps 1 and 2 unnecessary.

## Notes

`git diff main` in the worktree also shows hunks in services.tf around `openobserve_providers`. Those come from main moving ahead (7bb09c32f), not from this ticket. They will go away at merge, but whoever lands the ticket should rebase or merge main first.
