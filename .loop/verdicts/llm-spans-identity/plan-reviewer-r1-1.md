---
type: verdict
title: 'Verdict: llm-spans-identity plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of llm-spans-identity: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T12:26:44+00:00'
slug: llm-spans-identity
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up. The four spikes settle R1 to R3 for the cases they ran, and the plan still fits main after openobserve-logs: in alloy.hcl the trace leg is still `otelcol.processor.batch.default` feeding the Tempo and OpenObserve exporters, apart from the new log legs. Two risks the plan does not list could still break G1. Every spike used non-streaming calls, but Hermes and Claude Code stream (p1). And a wrapped Claude Code call ends up in two Sessions rows, because O1 copies Claude Code's own session id onto the root while the chat span gets the wrapper's UUID (p2).

## Checked

- Spikes 1 to 4: read each README outcome and spike 1's stdout and harness. Spike 1 sent the traceloop dimension without the old gen_ai.conversation.id header and ran the transform without the policy clause. Spike 3 ran the final statements in Alloy v1.19.2 and passed 13/13. Spike 4 measured POST 201, duplicate 400, PUT 200 and `free` cost status, including where a built-in price also matches.
- alloy.hcl 173-230 on main: the OTLP receiver, batch.default and both exporters are where the plan says. The config is a Nomad `template` inside a Terraform templatefile. The OTTL statements hold no `${`, `%{` or `{{`, and backslashes pass through unchanged (the existing `regex = "...\\."` lines show it). So the raw-string statements reach Alloy exactly as the spike ran them.
- bifrost.hcl otel entry (lines 242-254): `apply_trace_dimensions_to_child_spans` is absent today and `plugin_span_filter` includes no plugins, so turning on dimension merging adds no extra spans. Ollama keys allow `models: ["*"]`.
- hermes.hcl 159-178: today the plugin sends only `x-bf-dim-gen_ai.conversation.id`. No other caller in the repo sends x-bf-dim headers.
- openobserve_push_genai_settings.sh and its `terraform_data` trigger (`timestamp()`, so it runs on every apply). The script exits early once the mapping matches, so the pricing push has to go before that exit or get its own flow. That is for the build to sort out, not a plan risk.
- 2.0 facts: the outcomes match the prose. O5 needs O2 (the dimension merge), which is right. O4 is support and depends on everything else. I found no problem folded or split wrongly.

## Findings

- p1: none of the spikes behind O2 or O5 streamed. Hermes's main loop and Claude Code both stream, and the plan does not show that Bifrost merges the dimension onto a streamed chat span. That question needs a spike.
- p2: when Claude Code runs through the wrapper, O1's `set` statement writes Claude Code's own session id onto the root, while the chat span carries the wrapper's UUID. Sessions then lists each launch twice. Fix the copy condition, test it, and run the combined case through a spike.

## Notes

- Spike 4 left one case untested: real Ollama Cloud might answer with a response model name different from the request. Check this live during the build. It does not block the plan.
- The plan's model list is a fixed list. Any new Ollama Cloud model a caller picks will show as unpriced until someone adds it to model_pricing.json. The operator asked for all Ollama Cloud models at $0, so the docs (O4) should say the list needs updating.
- The tempo-removal plan is pending and also edits alloy.hcl. O1's test says Tempo is still fed straight from the batch processor, so whichever ticket lands second has to adjust that test.
- The plan does not say whether Hermes keeps the old gen_ai.conversation.id header next to the new one. Either way works, because both would carry the same id.
