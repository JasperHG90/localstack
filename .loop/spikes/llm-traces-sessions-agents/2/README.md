---
type: spike
title: Spike llm-traces-sessions-agents/2
description: in hermes-agent v0.23.4, does a bifrost provider plugin whose build_api_kwargs_extras returns extra_headers send x-bf-dim-gen_ai.conversation.id with the session id on gateway chat turns, stable per session, distinct across sessions, and on tool-loop calls?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:23:49+00:00'
slug: llm-traces-sessions-agents
n: 2
outcome_written: false
---

# Spike llm-traces-sessions-agents/2

in hermes-agent v0.23.4, does a bifrost provider plugin whose build_api_kwargs_extras returns extra_headers send x-bf-dim-gen_ai.conversation.id with the session id on gateway chat turns, stable per session, distinct across sessions, and on tool-loop calls?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-hermes-sess/run_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run_spike.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/run_spike.py`, which the command used
- `files/plugin_init.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/plugin_init.py`, which the command used
- `files/stub.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/stub.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/client.py`, which the command used
