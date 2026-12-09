---
type: spike
title: Spike bifrost-genai-traces/1
description: does Bifrost 2.7.0's otel plugin (trace_type genai_extension) export gen_ai spans over plain OTLP gRPC and HTTP to Alloy on loopback (127.0.0.1:4319/4320) that OpenObserve Enterprise v1.2.0's LLM Insights queries return?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:37:58+00:00'
slug: bifrost-genai-traces
n: 1
outcome_written: false
---

# Spike bifrost-genai-traces/1

does Bifrost 2.7.0's otel plugin (trace_type genai_extension) export gen_ai spans over plain OTLP gRPC and HTTP to Alloy on loopback (127.0.0.1:4319/4320) that OpenObserve Enterprise v1.2.0's LLM Insights queries return?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-bifrost/run/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost/run/fake_openai.py`, which the command used
