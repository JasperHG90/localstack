---
type: verdict
title: 'Verdict: mlflow-bifrost reviewer round 3'
description: 'reviewer verdict for round 3 of mlflow-bifrost: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T13:05:20+00:00'
slug: mlflow-bifrost
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Both findings sent back are fixed. Step 3 now names gpt-5-mini as the one
exception and says Bifrost sends it to DeepSeek. The Vault sign-in
prerequisite links to an existing reference page. The gates are green and
match the round's fingerprint. Verdict: pass.

## Checked

- Gates: `loopctl gate stamp` from the worktree passed pre_commit,
  cli_tests and eval rows r1 to r4, and printed "stamp green:
  7bdfadc299296288b957a3c014f3f265bec814d892a2ec544aaeb492e7e198be". That
  matches the fingerprint bound to this round.
- Step 3 of docs/how-to/find-issues-in-mlflow-traces.md now says "MLflow's
  key takes only `ollama/<model>` names, plus `gpt-5-mini`, which Bifrost
  sends to DeepSeek. Any other model is refused." That agrees with the
  routing I checked in round 2 (bifrost.hcl rule for gpt-5-mini on the
  mlflow key, spike 5) and with Step 2.
- The prerequisite links ../reference/vault-human-auth.md. The file exists
  and covers human Vault login, and links on to the log-in how-to.
- The summary ack under .okf/.acks/ now names ADR 0037, and `kmctl check`
  prints "all checks passed" with no warning.
- No checklist lines were printed, so `checklist` is `{}`.

## Findings

- f1: resolved in round 2, unchanged.
- f2: resolved in round 2, unchanged.
- f3: resolved. Step 3 names gpt-5-mini as the exception.
- f4: resolved. The prerequisite links docs/reference/vault-human-auth.md.
