---
type: spike
title: Spike openobserve-tool-calls/1
description: What does OpenObserve Enterprise v1.2.0 (production digest) count as a tool call in the Session view and Tool Hotspots, is there a setting that maps it, and what do production's Bifrost chat spans hold (Hermes and Claude Code)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:59:14+00:00'
slug: openobserve-tool-calls
n: 1
outcome_written: true
---

# Spike openobserve-tool-calls/1

What does OpenObserve Enterprise v1.2.0 (production digest) count as a tool call in the Session view and Tool Hotspots, is there a setting that maps it, and what do production's Bifrost chat spans hold (Hermes and Claude Code)?

The command exited 0:

```
python3 /tmp/claude-1000/s/982613833943/scratchpad/spike/spike_count_source.py
```

## Outcome

OpenObserve counts a tool call only as a span whose `gen_ai_operation_name` is `execute_tool`. That is candidate (a). The UI bundle in the production image's binary shows this in three places. The span classifier returns `tool_call` only for operation `execute_tool`. The Session view KPI counts those spans across the session's traces. Tool Hotspots skips every span whose operation is not `execute_tool` and names the tool from `tool_name`, `gen_ai_tool_name` or `operation_name`. The server-side tool SQL filters on `gen_ai_operation_name = 'execute_tool' AND gen_ai_tool_name IS NOT NULL` too. Nothing reads `tool_calls` from `gen_ai.output.messages` (rules out c), no other attribute counts (rules out b), and the gen_ai settings only map agent, id, env and version fields (rules out d).

Production (read-only aggregates, 7 days): no span anywhere has operation `execute_tool`. Claude Code sessions therefore show 0 tool calls as well as Hermes sessions, so the Responses/Anthropic versus Chat Completions input format is not the cause. Bifrost writes both callers' `gen_ai.output.messages` in one normalised shape: a JSON string holding a list of messages, each with `tool_calls: [{id, name, type, args}]` and `args` a JSON string. One mapping covers both. Hermes replies ask for 0 to 5 tools in the sample (36 replies with 2, 2 with 5). Claude Code replies asked for at most 1.

This settles R1: no OpenObserve setting maps tool calls, and something must add one `execute_tool` span (or row) per tool call. Alloy's OTTL cannot add a span, and turning the chat span itself into `execute_tool` would remove the LLM turn, so the Alloy route is out.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_count_source.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/spike_count_source.py`, which the command used
- `files/o2q.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/o2q.sh`, which the command used
