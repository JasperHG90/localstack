---
type: verdict
title: 'Verdict: hermes-sends-mail plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-sends-mail: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T13:04:44+00:00'
slug: hermes-sends-mail
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three round 1 findings are resolved, and I found no new risk that would break the plan.

## Checked

- The revised plan and its `facts.json`: the touches agree with each other and with the prose.
- Spike 2: README, stdout, run.json and both scripts. It ran Hermes 1.1.2 with `approvals.mode: off` and no plugin. With `allow`, both model calls send, so the harness reaches the tool. With `deny`, neither does, and a direct `registry.dispatch` still sends. In the source I read in round 1, `dispatch_tool` makes that same registry call.
- `.okf/decisions/`: 0083 is the highest number in use, so 0084 is free.

I ran no code or tests in this round.

## Findings

- p1: resolved. `SOUL.md` is in O1's touches.
- p2: resolved. ADR 0081 and `new:` ADR 0084 are in O2's touches.
- p3: resolved. R3 puts `deny` in the configuration, which holds without the plugin, and sends the configuration and plugin out before the server.

## Notes

Both spikes used a stand-in tool. The real card, the real MCP tool called from the tap, and Mail's own send are first tried in O1's check on the Mac, as the plan says. The deploy order is a step for whoever ships this, and no test will catch it if it is skipped.
