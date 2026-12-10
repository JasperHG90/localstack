---
type: spike
title: Spike llm-spans-identity/1
description: does Bifrost 2.7.0 with apply_trace_dimensions_to_child_spans copy x-bf-dim-traceloop.association.properties.session_id onto the chat <model> span, and does OpenObserve v1.2.0 turn it into gen_ai_conversation_id there next to gen_ai_agent_name, so Sessions filtered by agent lists it with tokens?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:42:21+00:00'
slug: llm-spans-identity
n: 1
outcome_written: true
---

# Spike llm-spans-identity/1

does Bifrost 2.7.0 with apply_trace_dimensions_to_child_spans copy x-bf-dim-traceloop.association.properties.session_id onto the chat <model> span, and does OpenObserve v1.2.0 turn it into gen_ai_conversation_id there next to gen_ai_agent_name, so Sessions filtered by agent lists it with tokens?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmspans/r1.py
```

## Outcome

Yes. With the production otel entry plus `apply_trace_dimensions_to_child_spans: true`, Bifrost 2.7.0 copied `x-bf-dim-traceloop.association.properties.session_id` (dotted name kept) onto both the root and the `chat inkling-2-small` client span. OpenObserve Enterprise v1.2.0 (prod digest) stored it as `traceloop_association_properties_session_id` and, on the chat span only, wrote `gen_ai_conversation_id` next to `gen_ai_agent_name` (agent mapping on `bifrost.virtual_key.name`) and 18 tokens. It did not do so on the stripped root, so the root does not count as an LLM span.
`GET /api/default/default/traces/session?filter=gen_ai_agent_name = 'vk-chatter'` (the UI's `filter` param) returned only `sess-c1`, `trace_count` 2, 36 tokens. Unfiltered it listed both invented sessions. Each call had exactly one span with `gen_ai_operation_name`. 11/11 checks passed.
This settles R1. Limits: 3 non-streaming calls, stub upstream behind the `ollama` provider, SQLite config store, API checked, not the browser.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/spike-llmspans/r1.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmspans/harness.py`, which the command used
- `files/stub_upstream.py`: a copy of `/tmp/claude-1000/spike-llmspans/stub_upstream.py`, which the command used
