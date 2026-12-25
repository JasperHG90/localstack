---
type: verdict
title: 'Verdict: postgres-dynamic-credentials reviewer round 3'
description: 'reviewer verdict for round 3 of postgres-dynamic-credentials: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T20:18:58+00:00'
slug: postgres-dynamic-credentials
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

This is a narrow round with only f5 sent back, and f5 is fixed. The fallback in the "Rolling Bifrost back to a static password" section now reverts the ticket's merge on a branch from current main. It applies `-target=nomad_job.bifrost` from that tree and says to skip steps 1 to 3. So no newer Bifrost change is lost, and the doc says plainly that the targeted apply sets the password. The gates are green.

## Checked

- Gates: I ran `gate_stamp postgres-dynamic-credentials` and it came back green with fingerprint 2f56eb174d9c. pre_commit and cli_tests both exited 0. Rows r1 to r6 passed with 7, 2, 3, 4, 5 and 3 tests.
- The text in .okf/components/postgres.md, lines 109 to 122. Step 3 is now just `nomad job revert bifrost 26`. The new paragraph starts with "skip steps 1 to 3", which makes it clear that this path replaces the manual password.
- Dependency pull of the targeted apply. I read the diff against a1f6c13ea. Reverting the merge brings back `bifrost_db_secret = vault_kv_secret_v2.bifrost_db_credentials.path` in services.tf. It also brings back that KV resource in secrets.tf, which reads `postgresql_role.role["bifrost"].name` and `random_password.password["bifrost"].result`. In database.tf it puts back `login = true` and a password on the role, and drops the `setsubtract` from `random_password.password`. `-target` includes the dependencies of its target. So the apply creates the random password, updates role bifrost to LOGIN with that password, and writes `default/bifrost/db`. It then registers the current jobspec with the plain `vault {}` block and `.Data.data.*`. That matches the doc's claim exactly. Round 2 already checked that a role update revokes only memberships bifrost itself holds, so minted users that are members of bifrost are not affected.
- "Then apply both roots": the order does not matter, and both orders are safe. Once Bifrost runs on the static path, nothing live uses the engine, the `postgres-bifrost` JWT role or its policy. If the applications root goes first, it removes the engine and its admin role, and the infrastructure policy is left as a string naming a path that no longer exists, which does no harm. If the infrastructure root goes first, it removes a JWT role and policy that no job uses any more. Step 4 on the main path uses the same unordered wording, so the two paths agree.
- "Nomad keeps only the last six job versions" matches Nomad's default `job_tracked_versions`.

## Findings

- f1: resolved in round 2, not sent back to this round.
- f2: resolved in round 2, not sent back to this round.
- f3: resolved in round 2, not sent back to this round.
- f4: resolved in round 2, not sent back to this round.
- f5: resolved. The fix in .okf/components/postgres.md lines 114 and 118 to 122 is the revert-and-target approach round 2 suggested. It states that steps 1 to 3 are skipped and that the apply sets a fresh password in both places.

## Notes

As round 2 said, main has moved ahead (for example `openobserve_providers` in services.tf). Bring main into the branch before landing.
