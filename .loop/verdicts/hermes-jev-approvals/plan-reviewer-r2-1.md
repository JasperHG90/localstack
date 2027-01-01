---
type: verdict
title: 'Verdict: hermes-jev-approvals plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-jev-approvals: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:19:13+00:00'
slug: hermes-jev-approvals
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings of round 1 are resolved, and I found no open risk that would break the revised plan.

## Checked

- Read the revised plan in full, and compared the outcomes, needs and touches in its facts with the prose.
- Read spike 7's outcome, output and hook code. All 17 failures ended in "escalate" on both calls, with no request to the chat model, and the good answer still ended in "approve". I did not run it again. In round 1 I ran the same hook on 402, a refused connection, 503 and a missing decision plugin, with the same result.
- Read how Hermes 1.1.2 picks a hook's answer (`get_plugin_error_classification`): the first valid one in registration order wins. No file below `deployments/` uses this hook today.
- Goal G1 now agrees with the table of turns, and the way round through a background command or a scheduled job is written out.

## Findings

- **p1**: resolved. The hook replaces the chain entry. Its one weak point, the hook plugin itself missing, is named in the plan and guarded by a test of the copy and of `plugins.enabled`.
- **p2**: resolved. O1 names `cli/tests/test_hermes_asks_diagnostician.py`, `services.tf` and the new plugin's two files, and O4 names a new decision record.

## Notes

- A hook that raises, or returns a reason Hermes does not know, counts as no answer, and then the fallback is back. So the test should run the shipped file, and check that it returns a known reason with `should_fallback: False` for `typesafe-jev` and nothing for other providers.
- Spikes 5 and 7 ran the hook outside the gateway. At the live check, look in Hermes's log that `approval_no_fallback` loaded.
- The number 0092 is free on this checkout. Another open pull request may take it first.
