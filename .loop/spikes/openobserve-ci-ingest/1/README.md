---
type: spike
title: Spike openobserve-ci-ingest/1
description: does Claude Code 2.1.346 in -p mode with ANTHROPIC_MODEL=ollama/glm-5.1 send any request under another model name (haiku background calls) or without the ANTHROPIC_CUSTOM_HEADERS session header or bearer token, with and without the haiku/sonnet/opus model pins?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T05:54:02+00:00'
slug: openobserve-ci-ingest
n: 1
outcome_written: false
---

# Spike openobserve-ci-ingest/1

does Claude Code 2.1.346 in -p mode with ANTHROPIC_MODEL=ollama/glm-5.1 send any request under another model name (haiku background calls) or without the ANTHROPIC_CUSTOM_HEADERS session header or bearer token, with and without the haiku/sonnet/opus model pins?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/r1_headers.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_headers.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/r1_headers.py`, which the command used
