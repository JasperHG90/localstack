---
type: spike
title: Spike bifrost-genai-traces/2
description: does an otel plugins entry added to config.json turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, and what turns it off again?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:03:37+00:00'
slug: bifrost-genai-traces
n: 2
outcome_written: true
---

# Spike bifrost-genai-traces/2

does an otel plugins entry added to config.json turn on Bifrost 2.7.0's otel plugin when the Postgres config store already holds data, and what turns it off again?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-bifrost2/run/spike.py
```

## Outcome

Did not answer the question. The postgres:18-alpine container exited at once because the host disk was full (0 bytes free on the overlay root, containerd could not write its metadata). No Bifrost boot ran. Superseded by the next run of the same script after freeing disk space.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-bifrost2/run/spike.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-bifrost2/run/common.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-bifrost2/run/fake_openai.py`, which the command used
- `files/otlp_sink.py`: a copy of `/tmp/claude-1000/spike-bifrost2/run/otlp_sink.py`, which the command used
