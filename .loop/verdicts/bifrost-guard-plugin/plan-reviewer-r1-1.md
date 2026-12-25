---
type: verdict
title: 'Verdict: bifrost-guard-plugin plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of bifrost-guard-plugin: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-17T18:39:11+00:00'
slug: bifrost-guard-plugin
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach is right: the built-in guard, one `llm.policies.guardrails` block, action `mask`, `toolInput` in scope. The expressions the plan prescribes are not. Eleven of the twelve miss a secret at the start of a line inside JSON held as a string, which is how chat completions and responses carry tool arguments. The count that justified `mask` used the same expressions on JSON text, so it has the same blind spot. Both can be fixed by revising the plan, after one spike.

## Checked

- Read the four spikes (README, scripts, output, run.json), `gateway.yaml`, `model_sync.py`, the jobspec, `tool_calls.sql`, the component page and the reference page.
- Read the v1.8.1 source: `apply_prompt_guard_regex`, the request text visitors for chat, messages and responses, `scan_text_runs`, `supports_prompt_guard`, and the Typesafe provider's formats.
- Ran the v1.8.1 image locally with spike 3's config and patterns, invented values and the fake provider. Each value was placed after a space, an equals sign, a newline and a tab, in tool arguments and in a tool result that is a JSON string, on chat completions and responses. I also sent a token in reasoning fields, in a tool description and in split text parts. Containers were removed afterwards.
- Confirmed the config path: no pattern holds a dollar sign or doubled braces, so Terraform, the Nomad template and `model_sync.py` should pass them through.
- Problems, goals and outcomes: P1 and P2 are separate causes, O2 does need O1, and the `touches` lists cover the files the prose names. Only G1 says something other than the prose and the evidence (p3).
- Dropping `depends_on: openobserve-moderation-judge` is right. That ticket measures decision-model questions, and pattern rules use none of its results. The ledger's `intent.depends_on` is a stale copy from the stub and should be refreshed, so it does not hold this ticket behind one that is still a stub.

## Findings

**p1: the patterns miss line starts inside JSON strings.** After a space or `=`, all twelve were masked. After an escaped newline or tab, all but the private key passed, on both APIs, in arguments and in JSON tool output. Anthropic tool input is safe, because the gateway visits its parsed strings. Spike 3 did not see this: its cases put each value at the start of a string or after a space. This is ordinary content, such as an agent writing a file with a token on its own line, or a tool that returns `{"output": "..."}`.

A spike should answer: which expressions mask each value after an escaped newline, carriage return and tab, keep the arguments valid JSON, and still give few false hits? Rust's regex has no look-behind. Dropping the leading `\b` suits distinctive prefixes, but `sk-or-` and `sk-admin-` would then match inside longer hyphenated words. Consuming the escape instead can break JSON when the text holds an escaped backslash before the `n`. O1's tests should include the line-start case.

**p2: spike 4 undercounts.** The span's messages are built with `toJson`, and `tool_calls.sql` keeps arguments as JSON text. The `vault` pattern matches a token on its own line in plain text and does not match the same message once JSON-encoded. So "no argument matched" and "731 prompts held no match" are not evidence for keys at a line start. The plan also leaves out two limits the spike states: Hermes's own system and user messages were not scanned, and OpenViking's prompts had two matches. Rerun the count with the corrected patterns and restate the result.

**p3: G1 and the Intent overclaim.** The chat visitor reads `content`, `tool_calls` and `function_call` only, so `reasoning_content` and `reasoning` pass, and tool definitions are not visited. All three leaked in the local run. The practical exposure is small, since a masked model rarely holds a secret to reason about, but G1 is absolute and eval rows written from it would fail. Narrow G1 to the four scopes, add these to the known gaps, and drop Typesafe from the first sentence.

## Notes

- Not findings. When a message has several text parts and one is masked, the gateway joins them into one part with spaces. The words survive but the part structure does not, so O1's "the rest of the text unchanged" should be tested on words.
- `openobserve-moderation-judge` still says its questions move to block in this ticket. Once this one closes, that pointer leads nowhere.
- No split is needed.
