---
type: verdict
title: 'Verdict: mlflow-bifrost reviewer round 2'
description: 'reviewer verdict for round 2 of mlflow-bifrost: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T12:54:27+00:00'
slug: mlflow-bifrost
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings that came back are fixed. The new how-to has the skeleton
shape, is linked from the tracing how-to and docs/README.md, and appears in
the regenerated how-to index. The mlflow key now sits above the kmctl CI
comment and has its own comment. Its UI labels match the operator's
screenshots and the existing tracing how-to. One sentence about judges is
wrong in a small way, and one prerequisite has no link. Both are plain doc
edits. Verdict: fix.

## Checked

- Gates: `loopctl gate stamp` from the worktree passed pre_commit,
  cli_tests and rows r1 to r4, and printed "stamp green:
  7f67a749c5f4173849e1ee947a71e188e6e007007357dd1fbbd86f30c06c7f01". That
  matches the round's bound fingerprint.
- Skeleton: `# How to` title, four H2s in order, Step 1 to 3 with no gaps.
  `tests/test_how_to_skeleton.py` passes (63). The page has front matter
  with description, stale_after and sources. `kmctl check` passes with one
  warning: summary.md is behind for ADR 0037, from earlier in this ticket
  and not from this round.
- Slop scan of the new page: no em dashes, no ` -- `, no semicolon
  splices, no tier-1 words. No prose line is over 80 columns.
- UI labels: the Detect Issues dialog screenshot (image.png) shows
  "Detect Issues", "Model", "OpenAI" and "Run Analysis". The nav screenshot
  shows "Experiments". The **Traces** tab already appears in
  send-traces-to-mlflow.md:86. Step 3 names no UI label for the judge form,
  so it claims nothing it cannot support.
- Behavior claims: gpt-5-mini on the mlflow key goes to
  ollama/deepseek-v4.1-flash (bifrost.hcl:148-150, spike 5). Other OpenAI
  catalog names fail: a bare name gets 400 "could not auto resolve a
  provider" and openai/... gets refused (spike 5). The judge takes
  `openai:/ollama/<model>` as free text, and "no API key" holds because the
  server env carries it (spike 1).
- Docs layout: steps only. The routing explanation in Step 2 warns of a
  trap the reader will hit, so it belongs in the step. The background stays
  in .okf/components/mlflow.md.
- services.tf: `bifrost_virtual_key.mlflow` is above the kmctl CI comment
  and has its own correct comment. kmctl_ci keeps its comment.

## Findings

- f1: resolved. The block moved above the kmctl CI comment
  (services.tf:954-965) and has its own comment.
- f2: resolved. docs/how-to/find-issues-in-mlflow-traces.md is linked from
  send-traces-to-mlflow.md and docs/README.md and listed in
  docs/how-to/README.md.
- f3: open, non-blocking. "A model name without `ollama/` is refused" is
  not quite true. A judge on `openai:/gpt-5-mini` sends model `gpt-5-mini`
  on the mlflow key, and the mlflow-detect-issues rule routes it to
  DeepSeek. Say that every name other than `ollama/<model>` or `gpt-5-mini`
  is refused, or drop the sentence.
- f4: open, non-blocking. The "sign-in to mlflow.lab.orangecluster.nl
  through Vault" prerequisite needs a link, for example to the sign-in
  step of send-traces-to-mlflow.md or to the edge routes reference.
