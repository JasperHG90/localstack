---
type: verdict
title: 'Verdict: redis-logins-survive-restart reviewer round 2'
description: 'reviewer verdict for round 2 of redis-logins-survive-restart: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T04:34:00+00:00'
slug: redis-logins-survive-restart
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings from round 1 are fixed, and the fixes broke nothing. Row r3 still waits for the live check after the merge and apply.

## Checked

- Compared the round 1 and round 2 trees with `git diff`: only three text edits, in `redis.md`, `database.tf` and `redis.hcl`. The staged tree equals the round 2 tree.
- Read each edit against the jobspec. The two edits in Terraform and the jobspec touch only `###` comments outside heredocs, so no template or script changed.
- Gates: `gate_stamp` ran green on tree 638d8c32: pre_commit, cli_tests, r1 (2 tests), r2 (2 tests), r5.
- Searched `.okf/`, `docs/`, `deployments/`, `cli/tests/`, `bootstrap/` and `README.md` for `secrets/redis.conf` and `requirepass`. The first is gone. The second is left in the new, correct comment in `redis.hcl` and in `tiles.json`, noted below.
- This was a narrow round: I did not review the rest of the change again.

## Findings

- f1: resolved. `.okf/components/redis.md` line 44 names `secrets/admin-password`, which is where the template writes.
- f2: resolved. The comment in `database.tf` matches what the start script does.
- f3: resolved. The comment moved unchanged to the template it describes, and the cache comment stays above `local/redis.conf`.

## Notes

- `deployments/applications/services/dash/tiles.json` line 96 still says "(requirepass)", as round 1 noted. It is outside this round.
