---
type: verdict
title: 'Verdict: hermes-github-app-tokens reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-github-app-tokens: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T15:43:32+00:00'
slug: hermes-github-app-tokens
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All four round-1 findings are fixed, and none of the fixes broke anything around it. I re-ran the gate stamp myself and it was green (fingerprint c6719539…).

## Checked

- f1: config.yaml now has `"$(cat /alloc/data/github-token)"`. In round 1 I showed that templatefile and HCL leave `$(` alone, so sh now gets the file's contents.
- f2: the r4 test now unescapes only `$${` (test file line 360), which is the same as templatefile. It also asserts that config.yaml holds no `$$(` (line 389), so a return to `$$(` fails the test.
- f3: `run()` now assigns `expiry = new_expiry` only after `write_atomic` returns. I read test_refresher_retries_a_failed_write. With the old code, the first failed write would set a 600 s expiry, which is above the 300 s margin, so the refresher would not retry. `dest` would then never appear and `wait_for` would fail. With the fix, the next poll mints and writes again, which gives exactly two write calls.
- f4: the terraform-roots.md apply-order section now says to apply the applications root only after the second infrastructure apply, because the hermes alloc fails while `hermes-github` is missing.
- gate_stamp: green. pre_commit, cli_tests, r1 to r6 and r10 all passed.

## Findings

- f1: resolved in deployments/applications/services/hermes/config.yaml.
- f2: resolved in cli/tests/test_hermes_github_tokens.py at lines 360 and 389.
- f3: resolved in github_token_refresher.py `run()`, and the new test covers it.
- f4: resolved in .okf/components/terraform-roots.md, Apply order.
