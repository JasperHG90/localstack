---
type: spike
title: Spike mlflow-to-openobserve/1
description: does the open-source OpenObserve v1.2.0 build show OTLP spans carrying gen_ai attributes in an LLM view, without an enterprise gate?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:54:11+00:00'
slug: mlflow-to-openobserve
n: 1
outcome_written: true
---

# Spike mlflow-to-openobserve/1

does the open-source OpenObserve v1.2.0 build show OTLP spans carrying gen_ai attributes in an LLM view, without an enterprise gate?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-llmview/check_llm_view.py
```

## Outcome

The `openobserve/openobserve:v1.2.0` image reports `build_type: opensource`. Its UI bundle has an AI section whose `ai/llm-insights` (Insights: latency, tokens, cost) and `ai/sessions` routes have `featureKey:null`, so no enterprise gate applies. Three OTLP/HTTP JSON spans carrying gen_ai attributes went in with a 200. They came back with 14 `gen_ai_*` columns, including auto-computed `gen_ai_usage_cost`. `GET /api/default/gen_ai/data_health` and `GET /api/default/default/traces/session` both returned 200, and the session API grouped the spans by `gen_ai_conversation_id`: 1 session, 3 traces, 132 tokens, plus the first user message.
Gated to enterprise or cloud (they redirect to `enterpriseFeatureLocked`): agent-graph, agent-behavior, discovery, queues, datasets, prompts, playground, experiments, remote-tasks, evaluations, plus the LLM providers and gen-AI agent mapping settings.
Memory (docker stats, single-node, local disk): 342 MiB idle, 343 MiB after ingest, 475 MiB after the LLM queries. That is one data point for risk 3.
Limit: the UI was checked through the served JS route table and the APIs it calls, not in a browser. This settles risk 2: the OSS build has an LLM Insights and Sessions view for gen_ai spans, but no evals or prompt playground.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_llm_view.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-llmview/check_llm_view.py`, which the command used
