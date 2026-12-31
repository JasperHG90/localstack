---
type: verdict
title: 'Verdict: hermes-morning-brief plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of hermes-morning-brief: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:13:58+00:00'
slug: hermes-morning-brief
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

No open risk that I found could break the plan. The last two findings are settled: the size limit is measured where
it counts, and the housekeeping jobs are out of the ticket.

## Checked

- The whole revised plan, and its facts against the prose. O1 fixes P2, O2 fixes P1 and O3 fixes P3, and each does.
  O2 and O3 wait for O1, which is right.
- The way of an answer through Hermes 1.1.2, read only on the Mac. `tools/mcp/handlers.py` returns
  `json.dumps({"result": ...}, ensure_ascii=False)` for a text answer without structured content. The server
  registers its tools with `structured_output=False`, so there is no second copy of the text.
- The hook `pre_tool_call` gets `api_request_id` (`hermes_cli/plugins.py`), so the plugin can count per round.
- The spikes cited are the same six as in round 1, and they still answer the risks that cite them.

## Findings

- **p1: resolved** in round 2, and still so.
- **p2: resolved** in round 2, and still so.
- **p3: resolved.** Six answers of 30,000, measured after the second wrapping, are 180,000. Hermes's text around
  each adds a few hundred characters. O1's check sends quotes and short lines through that wrapping.
- **p4: resolved** in round 2. The new numbering is consistent.
- **p5: resolved.** The outcome is gone, and the plan names it as not in this ticket.

## Notes

For the builder, not findings:

- The measure has to use `ensure_ascii=False` in both steps, as MacTools and Hermes do.
- The size limit is not covered by a spike. O1's tests are its only proof, so they should use Hermes's own way of
  wrapping, or a copy of it that names the version.
- The spike's guard covers the actions create, update and run of the cron tool. The plan says "change or run", so
  pause, resume and remove need a choice too.
