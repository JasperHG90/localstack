---
type: verdict
title: 'Verdict: loki-removal reviewer round 2'
description: 'reviewer verdict for round 2 of loki-removal: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:59:49+00:00'
slug: loki-removal
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This was a narrow round, and f1 is fixed. ADR 0058 line 73 now names the OpenObserve streams `nomad` and `journal`, which matches `"stream-name" = "journal"` in alloy.hcl. Nothing regressed, and my own stamp is green.

## Checked

- Read the ADR 0058 diff against base 2ebf9f9f3 and grepped it for "journal". Line 73 says `journal`. Line 24 says "every journald and Nomad task log line". That names the log source, the systemd journal, which alloy.hcl reads through `loki.source.journal` with `job = "journald"`. It does not name the stream, so it is correct as written.
- Skimmed the test_loki_removed.py diff for context on f2. Past-tense words must now sit within 60 characters of "Loki", four parametrized cases pin that, and the firewall and job checks cover both roots.
- Ran gate_stamp loki-removal myself. Fingerprint 025f0ca4df6a..., green. pre_commit exit 0. cli_tests exit 0. r1 passed 9 tests, r2 passed 64, r3 passed 5 and r4 passed 1792 (including kmctl check).

## Findings

- f1: resolved. `.okf/decisions/0058-remove-loki-openobserve-is-the-only-log-store.md:73` now says `journal`.
