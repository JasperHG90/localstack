---
type: spike
title: Spike llm-traces-sessions-agents/4
description: does OpenObserve v1.2.0 Enterprise's PUT /api/{org}/settings/gen_ai/agent_mapping take agent_name_fields ["bifrost.virtual_key.name"] (or the column form), and does its Agents API (/api/{org}/gen_ai/agents) then list Bifrost virtual key names?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:50:13+00:00'
slug: llm-traces-sessions-agents
n: 4
outcome_written: true
---

# Spike llm-traces-sessions-agents/4

does OpenObserve v1.2.0 Enterprise's PUT /api/{org}/settings/gen_ai/agent_mapping take agent_name_fields ["bifrost.virtual_key.name"] (or the column form), and does its Agents API (/api/{org}/gen_ai/agents) then list Bifrost virtual key names?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-llmsess/run/r3.py
```

## Outcome

Yes, both field forms work. On OpenObserve Enterprise v1.2.0, `GET /api/default/settings/gen_ai/agent_mapping` returns `{"agent_name_fields":[],"agent_id_fields":[],"env_fields":[],"version_fields":[]}` on a fresh org. `PUT` of that four-key body with `agent_name_fields: ["bifrost.virtual_key.name"]` returned 200 and the GET echoed it; the column form `["bifrost_virtual_key_name"]` did the same.
The mapping works at ingest: spans received after the PUT gain `gen_ai_agent_name=<key name>` on the `chat <model>` client span, the only span that carries `bifrost_virtual_key_name` (the root `/v1/chat/completions` span has neither). `GET /api/default/gen_ai/agents?start_time=..&end_time=..` listed `agent-alpha` (dotted form) 10 s after the 20 s ingest wait, and `agent-beta` (column form) after 40 s, so the registry lags by tens of seconds. A call made before the PUT (`agent-zero`) was never listed and its span got no `gen_ai_agent_name`: the mapping does not apply to old spans.
This settles R3. Limits: one call per key, fake upstream, Alloy path, API checked, not the browser UI; the PUT with empty id, env and version lists replaces OpenObserve's defaults for those.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/r3.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/harness.py`, which the command used
- `files/fake_openai.py`: a copy of `/tmp/claude-1000/spike-llmsess/run/fake_openai.py`, which the command used
