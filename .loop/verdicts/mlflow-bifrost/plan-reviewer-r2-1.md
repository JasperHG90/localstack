---
type: verdict
title: 'Verdict: mlflow-bifrost plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-bifrost: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T12:19:44+00:00'
slug: mlflow-bifrost
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are answered and nothing new could break the plan.

## Checked

- p1. Priority 9 is free. The config rules in `bifrost.hcl` hold 10 (passthrough) and 11 to 13 (tiers). `.okf/components/bifrost.md` records the hand-made store rules at 0 to 3 and the boot error a reused priority causes. 9 runs after the store rules and before the passthrough, which is the order spike 5 tested. r1 now fails on a priority outside 4 to 9.
- p2. `null_resource.bifrost_ready` carries `sha1(nomad_job.bifrost.jobspec)` in its triggers, so the `bifrost.hcl` edit always replaces it. r5 now expects that replacement, plus in-place updates to both jobs, and fails if Bifrost does not come back healthy. The plan names the restart's effect on every Bifrost client.
- Replacing the gate does not cascade. The existing virtual keys only `depends_on` it, which orders but does not replace them, and the provider endpoint comes from a literal in `triggers`, so it stays known at plan time.
- Facts against prose are unchanged from round 1 and still match: one behaviour outcome O1, fixes P1, needs none, and touches cover every file the prose changes.

## Findings

- p1: resolved. Priority pinned to 9, r1 checks 4 to 9.
- p2: resolved. r5 expects the bifrost_ready replacement and checks Bifrost comes back healthy.
