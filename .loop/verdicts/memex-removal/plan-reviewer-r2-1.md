---
type: verdict
title: 'Verdict: memex-removal plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of memex-removal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-29T18:44:46+00:00'
slug: memex-removal
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Round 2. p1 is resolved. The "Kept on purpose" list now names the `memex.md`
entry in `.okf/components/index.md`, and eval row r1's allowlist says the same
("`.okf/components/memex.md` and its generated entry in
`.okf/components/index.md`"). No open risk could break the plan.

## Checked

- The other generated indexes that name memex today regenerate from pages the
  plan touches, so they can lose memex: `.okf/nodes/index.md` (from
  `jetson-orin-nano.md`, in O4), and `.okf/proposals/index.md` (from
  `.okf/proposals/*.md`, in O4). `.okf/decisions/index.md` repeats ADR 0005's
  description and is already on the allowlist.
- The count of tracked files outside `.loop/` that name memex is still 93, the
  number the plan rests on.
- Since round 1 the plan changed only in the allowlist and r1. The destroy
  lists, apply order, file coverage and Problems/Goals/Outcomes facts that
  round 1 confirmed are unchanged.

## Findings

- p1 (test-mismatch, eval r1): resolved. The allowlist in the plan and in r1
  now includes the generated `memex.md` entry in `.okf/components/index.md`.

## Notes

Left to the build: the guard test has to allow one line of the components
index (the `memex.md` entry) rather than the whole file, or allow the file.
Either meets r1 as written.
