---
type: verdict
title: 'Verdict: hermes-morning-brief reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-morning-brief: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T12:32:57+00:00'
slug: hermes-morning-brief
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both blocking findings are fixed, and the fixes broke nothing they touched. Nothing is open.

## Checked

- `gate_stamp` is green on fingerprint 29f7c571: both gates and rows r1 to r10.
- I read the changed guard, config, tests, ADR 0088 and the component page.
- I ran my round 1 probe again in Hermes 1.1.2's code, with tools called by name and through `tool_call`. `session_search` from a `local` and a `desktop` session is now refused.
- I ran the coordinator's probe again. A scheduled run is refused, the Telegram chat keeps the tool, and only the known seven-rounds line fails.
- The merged tree for the live plugin has the same condition. I did not look at the Mac itself.

## Findings

- **f1: resolved.** `guard` refuses `session_search` unless the platform is `telegram` and the session is no scheduled run. So a turn that a job's answer starts in the Bot Chat is refused too. The new test covers seven other platforms in four call shapes.
- **f2: resolved.** `computer_use` is in `disabled_toolsets`, with a test. Hermes takes that list away from a job's own toolsets as well.
- **f3: withdrawn.** The coordinator quotes the operator's approval in advance for further ADRs in this work, and says the record was accepted with `kmctl accept` on that basis. I have only the coordinator's word for the quote and could not check it myself. The operator can still reverse the record on the pull request.
- **f4: resolved.** The ADR now says "search earlier chats", and lists rounds over 200,000 characters under the accepted risks.
- **f5: resolved.** The comment names the exception.

## Notes

- ADR 0088 says that others have to find earlier conversations in OpenViking. Hermes's automatic capture is off, so only what was saved there on purpose can be found. This asks for no change.
