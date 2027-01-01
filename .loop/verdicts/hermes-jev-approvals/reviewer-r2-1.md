---
type: verdict
title: 'Verdict: hermes-jev-approvals reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-jev-approvals: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T22:02:26+00:00'
slug: hermes-jev-approvals
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings of round 1 are fixed. One sentence added to ADR 0092 describes a measurement wrongly and needs a plain edit, which need not come back to me.

## Checked

- The recorded stamp of this round's tree (f161d408) is green: both gates and r1 to r20 exit 0. I did not run a new one. `kmctl check` passes.
- Read the diff of `oidc.tf`, the changed section of `.okf/components/hermes.md` and all of ADR 0092.
- Hermes's chat model is `ollama/deepseek-v4.1-flash:1214` in `config.yaml`, and the `ollama/` provider is ollama.com. So "Ollama Cloud sees them already" is true.
- `_persist_choice` in Hermes 1.1.2 stores the pattern for `Session` and `Always`, so the new table row and the new risk are true. After a refusal by the model, an answer counts for one run only.
- The plugin masks secrets before it writes its log, as the record says.
- Compared the waiting times with the output of spikes 4 and 7.
- r21 to r23 still hold.

## Findings

- **f1**: resolved. Line 697 says "drives an agent that runs commands", and only that comment changed.
- **f2**: resolved. The Decision names Ollama Cloud, says that d1 would run in the lab, and rejects TypeSafe as one more company.
- **f3**: my note of round 1 was loose, and the new sentence mixes two cases. In spike 4, the endpoint that sent its answer byte by byte took 46.2 s and ended in "approve", so it is neither an outage nor a question. The longest failure with the hook took 26.2 s (spike 7). Suggested text: "In an outage, every marked command in a chat becomes a question, after about 26 seconds at most in the test. A model that answers slowly can take longer: 46 seconds in one case."

## Notes

None.
