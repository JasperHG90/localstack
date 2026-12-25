---
type: spike
title: Spike llm-spans-identity/4
description: do $0 org pricing definitions (whole-name pattern with optional provider/ prefix, all-zero Default tier) pushed via POST/PUT /api/default/llm/models make OpenObserve v1.2.0 mark Bifrost 2.7.0 chat and embedding spans cost_status free, also over a built-in price?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:49:11+00:00'
slug: llm-spans-identity
n: 4
outcome_written: true
---

# Spike llm-spans-identity/4

do $0 org pricing definitions (whole-name pattern with optional provider/ prefix, all-zero Default tier) pushed via POST/PUT /api/default/llm/models make OpenObserve v1.2.0 mark Bifrost 2.7.0 chat and embedding spans cost_status free, also over a built-in price?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmspans/r3.py
```

## Outcome

Yes. On OpenObserve v1.2.0, `POST /api/default/llm/models` with `{"name", "match_pattern": "^(?:[^/]+/)?<re-escaped model>$", "enabled": true, "description", "tiers": [{"name": "Default", "prices": {"input": 0, "output": 0}}]}` returned **201** (not 200), with `source: "org"`. A second POST with the same name got 400. `PUT /api/default/llm/models/{id}` with the same body took a 1e-6 tier down to 0 and returned 200.
Spans received after the push were marked `gen_ai_usage_cost_status = 'free'` with `gen_ai_usage_cost = 0` for `inkling-2-small`, `gpt-oss:120b`, `embedding` (the embark embeddings CLIENT span) and `deepseek-v4.1-flash`. The last one also matches a built-in priced definition, so the org definition wins. Control `clef:27b`, with no definition, stayed `unpriced`. OpenObserve prices against the bare name: Bifrost strips the `ollama/` and `embark/` prefix, so request and response model are both the bare name. 12/12 checks passed.
This settles R3. Limits: the stub echoes the model name. Real Ollama Cloud could answer with a different response model name, which was not tested. The script that pushes the definitions must accept 201 from POST.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/spike-llmspans/r3.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmspans/harness.py`, which the command used
- `files/stub_upstream.py`: a copy of `/tmp/claude-1000/spike-llmspans/stub_upstream.py`, which the command used
