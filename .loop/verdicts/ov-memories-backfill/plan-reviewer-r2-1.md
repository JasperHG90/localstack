---
type: verdict
title: 'Verdict: ov-memories-backfill plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of ov-memories-backfill: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:42:18+00:00'
slug: ov-memories-backfill
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are settled by the revision. No open risk could break the plan: the chunk size is now the measured 70 KB, chunk record entries sit under NUL-led keys that prune cannot reach, and the plan facts match the prose.

## Checked

- Round 1 verdict `plan-reviewer-r1-1.md` and each of its findings against the revised plan and eval.
- `record.go`: `carryOverMark = "\x00carried-over"`. `catchup.go` `prune` deletes only keys with `strings.HasPrefix(key, prefix)`, so a NUL-led chunk key is never touched. Eval r4 now runs a catch-up pass between the two runs.
- `.okf/` Markdown sizes: the largest file without `index.md` is `components/openobserve.md` at 61.8 KB, so no single file goes over the 70 KB cap and every session stays within the measured size. Folder totals: components 465 KB, decisions 230 KB, proposals 84 KB, and the rest under 60 KB each. About 15 sessions is right.
- The dependency plan ov-memories-from-pushes gives the 70 KB chunking, records the session id before the messages go, and polls the commit task. The backfill reuses all three. Its spike 1 shows the consumer identity reaches `viking://user/jasper/memories/`, and `openviking.go` already has `fs/ls`, which the backup can build on.
- 2.0 facts: one behaviour outcome O1 fixes P1 and needs nothing in this ticket (the sender comes through ticket-level depends_on). Its touches cover the new subcommand, main.go, tests and docs that the prose names.

## Findings

- p1: resolved. The session cap is 70 KB, the size measured at about 37k tokens in 55 s.
- p2: resolved. Chunk keys start with a NUL byte, as carryOverMark does, and r4 checks that prune leaves them alone.

## Notes

These are points for the builder, not findings.
- `.okf/` has Markdown files at its root (`summary.md`, `manifesto.md`, `log.md`, about 56 KB together) that sit in no top-level folder. The plan's "one session per top-level folder" does not say where they go. Give them their own session rather than leaving them out, since the summary and manifesto are the densest knowledge.
- "Marks it sent after the commit": count a chunk as sent when the commit's background task completes, as the push sender does. A failed extraction then gets retried instead of being recorded as delivered.
