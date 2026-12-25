---
type: spike
title: Spike llm-spans-identity/2
description: 'does stripping the is_llm_trace keys from Bifrost 2.7.0 SERVER spans in Alloy (after copying session.id to gen_ai.conversation.id) lose LLM spans OpenObserve v1.2.0 needs: refused or failed calls, Claude Code sessions, embedding calls?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:45:44+00:00'
slug: llm-spans-identity
n: 2
outcome_written: true
---

# Spike llm-spans-identity/2

does stripping the is_llm_trace keys from Bifrost 2.7.0 SERVER spans in Alloy (after copying session.id to gen_ai.conversation.id) lose LLM spans OpenObserve v1.2.0 needs: refused or failed calls, Claude Code sessions, embedding calls?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-llmspans/r2.py
```

## Outcome

Partly: the planned transform loses one class of call. The same Bifrost 2.7.0 batch went untransformed to stream `raw` and transformed to `default` in OpenObserve v1.2.0. Spans with `gen_ai_operation_name` per call (raw, transformed): plain chat, two `x-claude-code-session-id` calls, an `x-bf-session-id` call, an embedding and an upstream 500 each went (2, 1). A governance refusal (403 `policy_model_blocked`) and an unknown key (401 `policy_access_denied`) went (1, 0). Bifrost makes no CLIENT span for those, so the root was their only LLM span, and stripping it removes them from the LLM views. The trace stays, with `gen_ai_error`.
Ruled out: Claude Code sessions break (Sessions lists `sess-cc1` with 2 traces and `sess-bf1` from the copied `gen_ai_conversation_id` on the root, though with 0 tokens and no agent filter match), and embeddings losing their agent (the CLIENT `embeddings embedding` span carries `bifrost_virtual_key_name` and `gen_ai_agent_name`).
R2 holds for refusals only. spike:llm-spans-identity/3 tests a transform that fixes this. 11/13 checks passed.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/spike-llmspans/r2.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmspans/harness.py`, which the command used
- `files/stub_upstream.py`: a copy of `/tmp/claude-1000/spike-llmspans/stub_upstream.py`, which the command used
