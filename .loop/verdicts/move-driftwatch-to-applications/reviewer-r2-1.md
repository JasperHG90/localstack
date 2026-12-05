---
type: verdict
title: 'Verdict: move-driftwatch-to-applications reviewer round 2'
description: 'reviewer verdict for round 2 of move-driftwatch-to-applications: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:20:32+00:00'
slug: move-driftwatch-to-applications
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Narrow round. f1 is fixed: the --out help now names the folder the default
writes to. The fix touched only the help string, and the default path is
unchanged.

## Checked

- Read applications/driftwatch/build_rerank_goldset.py lines 66-80. The help is
  now "where to write (default: deployments/applications/services/driftwatch/)",
  and the default expression still resolves to
  deployments/applications/services/driftwatch/rerank-goldset.jsonl.
- Ran `uv run --directory applications/driftwatch python build_rerank_goldset.py
  --help`, which prints the new text. Nothing else in the file changed.
- I did not run gate_stamp, as the briefing asked. No checklist lines.

## Findings

- f1: resolved. The help string at build_rerank_goldset.py:78 matches the
  default.
