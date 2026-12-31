---
type: verdict
title: 'Verdict: trace-analyst-evals plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of trace-analyst-evals: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T14:50:40+00:00'
slug: trace-analyst-evals
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Three of the four findings are resolved, and the approach holds. One is still open, and one question to the operator settles it: the plan reads a permission for one model as a permission for every model under `ollama/`, and for more text than was asked about. The alternative that needs no answer on models is to name `ollama/deepseek-v4.1-flash` only.

## Checked

By reading only.

- The rewritten plan, and the stub `trace-analyst-eval-jobs`.
- The permission as recorded in the `trace-analyst` plan and in ADR 0086 (commit cbebf9ef2).
- `internal/server/server.go`, `handler.go` and `traces.go` in that commit: how a conversation starts, which tools the agent gets, and how much trace text its model sees.
- `agentgateway_callers` in `deployments/applications/variables.tf`: `openobserve` may use every `ollama/` model, so the plan's list works at the gateway.
- R1 to R3 against their spikes. R3 now covers prompts only, and spike 3 shows that.

## Findings

**p1: resolved.** The plan names the conflict, amends ADR 0086 with a new record and changes the pinned test. The report run gets no tool that writes, and a Go test checks that. What a steered conversation can do is bounded by the limits, the models and the grants.

**p2: resolved.** Eval jobs moved to a ticket of their own, whose checks leave out the caller `openobserve`. Experiments and playground runs share a daily limit that survives a restart, and the digest tells the analyst's experiment calls apart.

**p3: open, much smaller.** Copying by code, the masking, leaving out items that held a secret, the limit of 200 and withholding the decision provider all answer the finding. The permission does not hold as written, for two reasons:

- **The models.** The plan says "The operator allowed ollama for trace text on 2026-12-31". The `trace-analyst` plan and ADR 0086 record that day's permission for `ollama/deepseek-v4.1-flash`, and the question put to the operator was about that model. The short answer can be read as the provider or as the model. The provider is the same, which makes the wider reading likely, but the plan should not choose it for the operator.
- **The text.** The permission was given for a report whose model sees at most 200 characters of a tool call's arguments, 400 of its result, and no prompt. An experiment sends the item itself, which can be a whole prompt, and the dataset keeps it until the operator deletes it.

To settle it, ask the operator one question: may whole masked prompts and tool calls go to any model under `ollama/`, and stay in `analyst_items` until deleted? List that as a risk with the operator's acceptance, and have the new decision record state it. If the operator says one model only, the code's list becomes that name, and experiments compare prompts and not models. The plan's Intent then has to drop "or model".

**p4: resolved.** O1 is experiments only and matches the prose. Its touches name the Go code, the login, the push, the test and the decision index.

## Notes

- Deleting an item from the dataset may leave its text in the results of experiments that used it. Not checked. The README step on deleting items should cover it.
- The stub's two open risks are the right ones to spike before it is built. They do not affect this plan.
