---
type: verdict
title: 'Verdict: onboard-workflow-how-to plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of onboard-workflow-how-to: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T08:17:36+00:00'
slug: onboard-workflow-how-to
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No risk found that could break this plan. It adds one how-to that describes
a process that already exists, and its 2.0 facts match the prose.

## Checked

- Every input the page relies on exists: `onboard-repo` asks for the four
  inputs the plan lists (repo, workflow, sync docs, folders), hands back the
  role key `<repo>-<workflow stem>` and a pinned `origin/main` SHA, and
  prints the caller workflow (`.claude/skills/onboard-repo/SKILL.md`, the
  input list and section 6).
- The first-run error strings the page can cite exist in the actions:
  `Vault refused role` (`.github/actions/lab-auth/action.yml:101`) and
  `Vault refused identity token` (`.github/actions/openviking-sync/action.yml:49`).
- The audience fits `docs/how-to/`: the reader uses the lab from another
  repository and does not work on this one, so `docs-layout` puts the page in
  `docs/`, not `.okf/`. The behaviour it describes already exists, so
  `docs-describe-what-exists` holds.
- The 2.0 facts match the prose: one problem, one goal, one `behaviour`
  outcome that ships alone, and `touches` names the new page and both how-tos
  the prose says will link to it.

## Findings

None.

## Notes

Left to building: the `checked by` gates (the skeleton test and
`kmctl check`) do not check that every path, input and error string named
exists. The builder has to check that by hand against the files above.
