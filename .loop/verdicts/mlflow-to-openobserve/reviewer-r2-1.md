---
type: verdict
title: 'Verdict: mlflow-to-openobserve reviewer round 2'
description: 'reviewer verdict for round 2 of mlflow-to-openobserve: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-08T19:07:26+00:00'
slug: mlflow-to-openobserve
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This was a narrow round. Both findings sent back are fixed and the stamp is green on fingerprint 612d71a0. The change can be committed.

## Checked

- f1: docs/how-to/send-traces-to-openobserve.md lines 55 to 57 now say the span must start within the last 5 hours, the default of `ZO_INGEST_ALLOWED_UPTO`, and that OpenObserve answers an older span with a 200 that counts it under `rejectedSpans`. This matches the v1.2.0 source cited in round 1. The step's command still takes its times from the clock.
- f2: docs/reference/vault-human-auth.md line 116 now reads "every oauth2-proxy job asks only for `openid` and admits whoever".
- I ran gate_stamp for mlflow-to-openobserve myself. It came back green on fingerprint 612d71a09d8a…: pre_commit, cli_tests and eval rows r1 (19 passed), r2 (14), r3 (4) and r4 (29) all passed, none cached. The staged file list is the same set of files as round 1. loopctl kept no round-tree diff, so I checked the two fixed lines and the text around them directly.

## Findings

- f1: resolved at docs/how-to/send-traces-to-openobserve.md:55.
- f2: resolved at docs/reference/vault-human-auth.md:116.

## Notes

After gate_stamp, loopctl put off its state commit in the primary checkout. The kmctl-check hook rewrote .okf/proposals/index.md there and clashed with unstaged changes. That is primary-checkout state outside this ticket's tree, but the operator should clear it.
