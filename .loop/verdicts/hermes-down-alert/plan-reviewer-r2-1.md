---
type: verdict
title: 'Verdict: hermes-down-alert plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-down-alert: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:58:06+00:00'
slug: hermes-down-alert
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision resolves p1, and I see no open risk that could break the plan.

## Checked

- Read the revised plan and the corrected spike outcome.
- The keep rule: adding the name with `.*` for the job keeps the shape ADR 0048 and `cli/tests/test_openobserve_dashboards.py` require. I counted the series in round 1 (2,294 kept, 133 added) and did not count again.
- The three groups: my round 1 range query showed a series each for `hermes`, `tunnel` and `runtime`. All were 0 at the reboot, and no deployment gap came near five minutes. Comparing each series with 0 therefore works for `tunnel` too.
- Facts against prose: O1 now covers every group and lists the test file and `docs/reference/monitoring.md`. O2 matches the prose.

## Findings

**p1**: resolved. The plan keeps the metric for every job instead of two, cites ADR 0048 and the budget, and names the files.

## Notes

- Still untried: the sandbox VM stopping while the Mac stays up. The live look could cover it.
- When the whole Mac goes, up to three alerts arrive, one per group.
- ADR 0048 asks the builder to count the live series again before the apply.
