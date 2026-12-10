---
type: spike
title: Spike llm-traces-sessions-agents/2
description: in hermes-agent v0.23.4, does a bifrost provider plugin whose build_api_kwargs_extras returns extra_headers send x-bf-dim-gen_ai.conversation.id with the session id on gateway chat turns, stable per session, distinct across sessions, and on tool-loop calls?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:23:59+00:00'
slug: llm-traces-sessions-agents
n: 2
outcome_written: true
---

# Spike llm-traces-sessions-agents/2

in hermes-agent v0.23.4, does a bifrost provider plugin whose build_api_kwargs_extras returns extra_headers send x-bf-dim-gen_ai.conversation.id with the session id on gateway chat turns, stable per session, distinct across sessions, and on tool-loop calls?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-hermes-sess/run_spike.py
```

## Outcome

A `bifrost` drop-in plugin subclassing `ProviderProfile`, whose `build_api_kwargs_extras` returns `({}, {"extra_headers": {"x-bf-dim-gen_ai.conversation.id": session_id}})`, puts that header on the wire in `nousresearch/hermes-agent:v0.23.4`. The test ran `hermes gateway run` with the api_server platform and a stub Bifrost, and sent three Open WebUI-style turns: two in conversation A, the first with a `read_file` tool loop, and one in conversation B.
All 4 main-loop calls (with tools, streamed) carried a non-empty value. A's 3 calls (the tool call, the follow-up after the tool, and the second turn) all sent `api-8e7c6ce9664ee5eb`. B sent `api-30fa4874dda766d3`. Each value equals the `X-Hermes-Session-Id` the gateway returned. That rules out an empty `session_id` and dropped `extra_headers` on the gateway chat path, and settles risk R4.
Limits: 2 auxiliary calls (no tools, not streamed, the session title) had no header. The auxiliary client calls the same hook, but does not pass `session_id` there. Telegram was not driven. It builds `AIAgent` with its own session id through the same transport, but that was not tested. The run used a stub, not Bifrost 2.7.0 (see R1), and a four-line config, not the jobspec config.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run_spike.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/run_spike.py`, which the command used
- `files/plugin_init.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/plugin_init.py`, which the command used
- `files/stub.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/stub.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/spike-hermes-sess/client.py`, which the command used
