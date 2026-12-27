---
type: verdict
title: 'Verdict: loop-board-from-code plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of loop-board-from-code: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T09:54:35+00:00'
slug: loop-board-from-code
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk would break the plan. The spike answers the one listed risk, and the facts match the prose.

## Checked

- Listed risk: read the spike's README, stdout, run.json and script. With the board token in CI, the REST call by login returned 201 and the view read back as `BOARD_LAYOUT` with `Stage` as its columns. The numeric id returned 404, as the plan says. The probe used Stage only; Horizon is the same kind of field.
- "GitHub cannot change the columns of a view": read-only GraphQL introspection shows `updateProjectV2View` takes name, layout, filter and configuration, and configuration holds only `visibleFieldIds`. The claim holds for GraphQL. REST was not checked for an update call.
- Replacing a view: `deleteProjectV2View` exists and takes `viewId`. It has never been run. If it is refused, the new view is already there, so the cost is a leftover view and a failed run, provided a rerun skips creating when a correct view exists, as the spike's script does.
- Code on origin/main: `Board` looks the project up by number under `viewer`, `ensure_fields` creates missing fields, and the workflow passes `--project 3`. The `touches` cover these places.
- Problems, Goals, Outcomes: O1 can ship alone, O2 is support and needs O1, and both fix P1.

## Findings

None.

## Notes

Not findings, for the builder:

- O2 says "with commands only", but the how-to's first step makes a classic token on a GitHub web page. That one browser step stays for first setup and token expiry. The how-to should say so.
- Keep the check that skips creation when any view of that name already has the right columns, so a failed delete cannot add a view every hour.
- ADR 0073 calls for a private board. The spike did not record a new project's visibility. Check it on a created project, or set it.
- The title in the workflow must equal the existing project's title exactly, or the first run makes a second board. I could not read the title: the local token lacks the project scope.
- The live run after the merge meets an existing project, so it will not exercise creating a project or replacing a changed view unless someone sets that up.
