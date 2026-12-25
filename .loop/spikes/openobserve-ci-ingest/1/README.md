---
type: spike
title: Spike openobserve-ci-ingest/1
description: does Claude Code 2.1.346 in -p mode with ANTHROPIC_MODEL=ollama/glm-5.1 send any request under another model name (haiku background calls) or without the ANTHROPIC_CUSTOM_HEADERS session header or bearer token, with and without the haiku/sonnet/opus model pins?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T05:54:13+00:00'
slug: openobserve-ci-ingest
n: 1
outcome_written: true
---

# Spike openobserve-ci-ingest/1

does Claude Code 2.1.346 in -p mode with ANTHROPIC_MODEL=ollama/glm-5.1 send any request under another model name (haiku background calls) or without the ANTHROPIC_CUSTOM_HEADERS session header or bearer token, with and without the haiku/sonnet/opus model pins?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/r1_headers.py
```

## Outcome

Ran Claude Code 2.1.346 (`claude -p "say hi" --max-turns 3 --allowedTools Bash`, clean HOME, stdin closed) against a fake Anthropic endpoint on 127.0.0.1. The first reply asked for a Bash tool call, so the run made 2 POST /v1/messages calls (streamed). Both runs, with the haiku/small-fast/sonnet/opus pins and with only ANTHROPIC_MODEL, sent only those 2 calls. Every call named `ollama/glm-5.1`, carried `Authorization: Bearer` (no x-api-key) and carried the `x-bf-dim-traceloop.association.properties.session_id` header from ANTHROPIC_CUSTOM_HEADERS. No haiku-class background call happened (no title, summary or Bash-prefix call). This rules out both halves of R1 for `-p` runs of this version, and settles risk R1.
Limits: the fake endpoint saw one short tool loop, not a long session that could trigger compaction. claude-code-action may pin a different CLI version. Outside the base URL, the CLI also tried 2 CONNECTs to api.anthropic.com, which the proxy refused, and the run still exited 0. Setting CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC in CI would avoid that traffic. Pin the haiku/small-fast model anyway, since it costs nothing.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_headers.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/r1_headers.py`, which the command used
