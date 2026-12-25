---
type: spike
title: Spike bifrost-guard-plugin/1
description: What do agentgateway 1.8.1's pattern guards mask, miss, log and cost with the lab's two-key, retry and eviction setup?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T09:28:22+00:00'
slug: bifrost-guard-plugin
n: 1
outcome_written: true
---

# Spike bifrost-guard-plugin/1

What do agentgateway 1.8.1's pattern guards mask, miss, log and cost with the lab's two-key, retry and eviction setup?

The command exited 0:

```
python3 /tmp/claude-1000/s/970455183487/scratchpad/spike/guards.py
```

## Outcome

Settles that the stock image can do the job. No plugin or second service is needed. All keys and numbers were invented, and the provider was a fake.

**Do not copy the patterns from here.** The BSN pattern in this `guards.py` can break tool arguments. Spike 3 has the corrected set.

- One `llm.policies.guardrails` block covers every model, the two-key Ollama entries included.
- `mask` hid all 12 formats from the provider in a chat message. A Vault token and a private key were also hidden in tool arguments, and the arguments stayed valid JSON. The token was hidden in every part of chat completions, Anthropic messages and responses calls, signed thinking aside.
- `scope` must name `toolInput`. The default leaves secrets in tool arguments.
- **Not covered:** signed thinking blocks and embeddings. Source at v1.8.1 (`supports_prompt_guard`) also skips rerank, decisions, token counts, realtime and passthrough routes.
- **The trace keeps the raw prompt.** The provider got `<masked>`, and the span's `gen_ai.input.messages` still held the secret. The spike used a shorter expression than the lab's, which reads `request.body` too.
- A span attribute can read `guardrails` and say that a call was masked. The metric `agentgateway_guardrail_checks_total` has only phase and action. With one guard per rule, the log shows the hit by position, never by name.
- `reject` with the default 403 put a healthy Ollama key out of use: the next 20 clean calls all went to the other key. With 400 they stayed spread.
- The built-in card rule replaced 94 of 1000 microsecond timestamps, the format OpenObserve uses. They start with 1 and one in ten passes the Luhn check.
- Cost on this laptop: about 10 ms more on a 3 MB prompt, nothing visible at 100 kB, and no more memory. Not measured on radxa.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guards.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/spike/guards.py`, which the command used
- `files/upstream.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/spike/upstream.py`, which the command used
