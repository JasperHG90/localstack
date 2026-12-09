---
type: spike
title: Spike bifrost-genai-traces/1
description: does Bifrost 2.7.0's otel plugin (trace_type genai_extension) export gen_ai spans over plain OTLP gRPC and HTTP to Alloy on loopback (127.0.0.1:4319/4320) that OpenObserve Enterprise v1.2.0's LLM Insights queries return?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:38:10+00:00'
slug: bifrost-genai-traces
n: 1
outcome_written: true
---

# Spike bifrost-genai-traces/1

does Bifrost 2.7.0's otel plugin (trace_type genai_extension) export gen_ai spans over plain OTLP gRPC and HTTP to Alloy on loopback (127.0.0.1:4319/4320) that OpenObserve Enterprise v1.2.0's LLM Insights queries return?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-bifrost/run/spike.py
```

## Outcome

Yes. Bifrost 2.7.0 (otel plugin v1.6.9), sharing a network namespace with Alloy v1.19.2 like `network_mode=host`, exported to plaintext loopback both ways: `protocol: grpc` with `collector_url: "127.0.0.1:4319"` (bare host:port), and `protocol: http` with `collector_url: "http://127.0.0.1:4320/v1/traces"` (full path; the HTTP client POSTs to the URL as given). `insecure` defaults to true and means plaintext gRPC. Alloy forwarded to OpenObserve Enterprise v1.2.0 with an `o2oi_` org ingestion token, and logged no warnings.
Each chat call made 26 spans: 24 `plugin.*` hook spans with no gen_ai fields, plus 2 that both carry `gen_ai_operation_name=chat`, `gen_ai_provider_name=openai`, request and response model, input/output/total tokens and cost. Those are the root `/v1/chat/completions` server span (9/7/16 tokens) and the `chat gpt-4o-mini` client span (11/7/18). The LLM Insights token-trend SQL, copied from the v1.2.0 UI bundle (it filters on `gen_ai_operation_name` and `gen_ai_response_model` not null), returned the model at 34 tokens. `gen_ai/data_health` returned 200.
Caveats for the plan: LLM Insights counts each call twice, because both spans qualify. No `gen_ai_conversation_id` or agent name is set, so Sessions stays empty and data_health warns. `trace_type` is stored but not branched on in v1.6.9. The run needed `enforce_auth_on_inference: false` because it used no virtual key. Production uses keys, which does not change tracing.
This settles R1. Limits: one canned non-streaming call per protocol, a fake OpenAI upstream, the UI checked through its queries rather than in a browser, and Bifrost on SQLite rather than the Postgres config store.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/fake_openai.py`, which the command used
