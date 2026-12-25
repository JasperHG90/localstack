---
type: verdict
title: 'Verdict: bifrost-guard-plugin plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of bifrost-guard-plugin: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-17T19:08:09+00:00'
slug: bifrost-guard-plugin
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

No open risk could break this plan. p4 is resolved: the prescribed set masks the `AQ.` Google form and a labeled AWS secret key, and the plan states what it still misses. One AWS gap is not in the plan's list; see the notes.

## Checked

- Reran spike 7's script on the real v1.8.1 image with the same result: 1,512 texts, no leak, no broken JSON, no other change, no near miss masked. Spike 5's set leaked the three new formats. The script's check is sound: each text must equal the prefix, what may stay visible, `<masked>` and the suffix.
- Spike 7 covers chat completions and responses only. I ran its set on Anthropic messages too: 63 calls, each value in the system prompt, a message, a tool result and two places in tool input. All were masked.
- Sent 11 more invented values through the image, as a message and as tool arguments. See the notes for those that passed.
- Spike 8 uses the same `patterns.json` as spike 7, and its output supports the plan's figures. I read its script and did not query live traces.
- Wiring: no pattern holds a dollar sign, `%{` or doubled braces, and the config goes through `jsonencode(yamldecode(templatefile(...)))`, so the Nomad template should leave the patterns alone. I did not render the real config with the guard in it.
- Problems, goals and outcomes match the prose. P1 and P2 are separate causes, O2 needs O1, and `touches` covers what the prose says changes.

The containers and the network were removed.

## Findings

**p1: resolved.** Every format is masked after all twelve separators.

**p2: resolved.** Spike 8 recounts with the final set, Hermes's whole prompts included.

**p3: resolved.** G1 and the known gaps match what the gateway visits.

**p4: resolved.** Both forms are masked on all three APIs, in messages and tool arguments. The plan now prescribes spike 7's file, says the Google prefix comes from a forum, and has the builder check it against the shape of the cluster's own key.

## Notes

Not findings. None changes the approach, and all can be handled while building.

- The AWS known gap is narrower than the truth. A labeled key in double quotes outside JSON also passes, such as `export AWS_SECRET_ACCESS_KEY="..."`, a common form. So do `--secret-access-key KEY`, the `aws configure` prompt `AWS Secret Access Key [None]: KEY`, and a key after a tab. `bsn="..."` in double quotes passes too. The docs should list these, so that nobody takes labeled AWS keys as covered. Allowing a quote in the match is not the fix, since it would break JSON arguments. Hyphens and spaces in the label could be added, with spike 7's script rerun.
- If the cluster's Gemini key has another shape, the pattern changes, and spike 7's script must be rerun on the result. O1's check already asks for that run.
- Spike 8 says 2,070 prompts of other callers and 201 of OpenViking's hold no text in the trace. The plan leaves this out. The counts for Claude Code and Hermes, on which `mask` rests, are not affected.
- `openobserve-moderation-judge` still says its questions move to block in this ticket.
- No split and no further spike is needed.
