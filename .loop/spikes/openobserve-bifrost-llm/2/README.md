---
type: spike
title: Spike openobserve-bifrost-llm/2
description: in gateway mode, what path, auth header and model field does the o2-ai v0.80.1 agent send, and does Bifrost 2.7.0 with enforced auth accept it as a virtual key and route ollama/deepseek-v4.1-flash?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:58:36+00:00'
slug: openobserve-bifrost-llm
n: 2
outcome_written: true
---

# Spike openobserve-bifrost-llm/2

in gateway mode, what path, auth header and model field does the o2-ai v0.80.1 agent send, and does Bifrost 2.7.0 with enforced auth accept it as a virtual key and route ollama/deepseek-v4.1-flash?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r2r5/r2_gateway.py
```

## Outcome

Gateway mode works against Bifrost. The test chain ran in local docker: the o2-ai v0.80.1 agent, then a capture proxy, then Bifrost 2.7.0 (`enforce_auth_on_inference`, auth on, sqlite), then a fake ollama upstream. The agent had a virtual key `openobserve` limited to ollama / `deepseek-v4.1-flash`.
- The agent POSTs `{O2_AI_GATEWAY_URL}/v1/chat/completions`. It adds `/v1` itself unless the URL already ends in `/v1` (`src/llm/__init__.py`), so give it Bifrost's bare base URL.
- `O2_AI_API_KEY` goes out as `Authorization: Bearer <key>` (OpenAI SDK). Bifrost accepted it as the virtual key: 200, and routing_info showed provider ollama, model deepseek-v4.1-flash.
- The model comes from the body. LiteLLM strips only its own `openai/` prefix, so body `model` = `O2_AI_MODEL` exactly. `x-ai-eg-model` carries the same value and Bifrost ignores it. Set `O2_AI_MODEL=ollama/deepseek-v4.1-flash`. The bare name also routed here, but only because the fake catalog listed it.
- Each call carried 8 built-in tools plus any MCP tools. Calls were non-streaming even on `/o2-ai/query/stream`. The MCP endpoint was unreachable, and the agent still answered.
- New finding: title generation (default on, streaming path) skips the gateway. It calls `{O2_AI_PROVIDER}/{O2_AI_MODEL}` directly, and with the provider unset (default `anthropic`) the agent copies `O2_AI_API_KEY` into `ANTHROPIC_API_KEY`. It tried `api.anthropic.com` with the Bifrost key, and only the no-egress network stopped it. So set `O2_TITLE_GENERATION_ENABLED=false`. History compaction (`litellm.acompletion` with no base_url) skips the gateway the same way, once history is long.
This settles R2. Limits: a fake upstream, sqlite in place of Postgres, a key made over the admin API, and one question per model setting.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_gateway.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r2r5/r2_gateway.py`, which the command used
