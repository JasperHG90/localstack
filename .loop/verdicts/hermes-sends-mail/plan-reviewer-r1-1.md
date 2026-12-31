---
type: verdict
title: 'Verdict: hermes-sends-mail plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-sends-mail: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T12:39:29+00:00'
slug: hermes-sends-mail
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: a plugin-owned card, a hook that blocks the sending tool, and a send by the plugin after the tap. R1 and R2 are answered by the spike. Three things need a revision: two gaps in the touches, and one unlisted way for the model to send without a card. None needs a rethink.

## Checked

- Spike 1: README, stdout, stderr, run.json and script. An allowed user's tap reaches the plugin and a stranger's does not. The hook stops a direct call and one through `tool_call`, and the plugin's own dispatch still runs. It posted no card and sent no mail, and says so.
- A local Hermes source checkout (its pyproject says 1.0.6, not the deployed 1.1.2), read only. `approvals.tools` cuts at 600 characters. A plugin's `approve` goes through `_run_approval_gate` without `require_human`, so `approvals.mode: off` lets it through. The Intent's reasons for an own card are right. `register_sdk_button` runs the handler in a thread, and `dispatch_tool` goes straight to the registry.
- `mac_tools_guard.py`, `server.py`, `config.yaml`, `SOUL.md`, the macos_hermes role, ADR 0081 and ADR 0082.
- The facts against the prose: problem, goal, kinds and needs match. The touches do not.

## Findings

- p1: `SOUL.md` line 47 says "Nothing you have sends mail or messages for them, except a shortcut they built". The model reads this in every session. Add the file to O1's touches.
- p2: O2's title and the Intent name a decision record. Add the new record and ADR 0081 (a dated correction, as was done for ADR 0082) to O2's touches.
- p3: ADR 0081 accepted "if Hermes does not load the plugin" for tools that read and draft. Sending is a larger harm, and the two halves are deployed by different tools. A likely fix is `mcp__mac__mail_send: deny` under `approvals.tools`, with the config and plugin deployed before the server. In the source I read, that rule is enforced where the model's calls are dispatched and not in `registry.dispatch`, so the plugin should still be able to send. The spike did not test this: a short spike on 1.1.2 should answer "does `deny` stop the model while the plugin's dispatch still works?".

## Notes

Not findings, for the build: show the sending account on the card if Mail has more than one, and refuse invisible or direction-changing characters, as the guard does for shortcuts.
