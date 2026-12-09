---
type: spike
title: Spike bifrost-genai-traces/4
description: does an otel plugins entry in config.json (with or without source_of_truth "config.json") turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, what turns it off, and does PUT /api/plugins/otel work?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:56:40+00:00'
slug: bifrost-genai-traces
n: 4
outcome_written: false
---

# Spike bifrost-genai-traces/4

does an otel plugins entry in config.json (with or without source_of_truth "config.json") turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, what turns it off, and does PUT /api/plugins/otel work?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-bifrost3/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost3/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost3/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost3/fake_openai.py`, which the command used
- `files/otlp_sink.py`: a copy of `/tmp/claude-1000/spike-bifrost3/otlp_sink.py`, which the command used
