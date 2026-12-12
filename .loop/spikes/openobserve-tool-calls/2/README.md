---
type: spike
title: Spike openobserve-tool-calls/2
description: Can an OpenObserve v1.2.0 realtime pipeline on the traces stream add one execute_tool row per tool call in a Bifrost chat span's gen_ai.output.messages, keeping every span once, so the Session view's tool count reads them?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:59:59+00:00'
slug: openobserve-tool-calls
n: 2
outcome_written: true
---

# Spike openobserve-tool-calls/2

Can an OpenObserve v1.2.0 realtime pipeline on the traces stream add one execute_tool row per tool call in a Bifrost chat span's gen_ai.output.messages, keeping every span once, so the Session view's tool count reads them?

The command exited 0:

```
BRANCHES=8 /tmp/claude-1000/s/982613833943/scratchpad/spike/run.sh spike_branches.py
```

## Outcome

Yes, through branches. This ran on local docker with the production image digest and invented spans sent over OTLP, with the agent mapping from git applied.

A single VRL function cannot add rows to a traces pipeline. A row function that returns an array drops the record, so the chat span was lost (`exp_arr.vrl`). `#ResultArray#` mode is ignored in a realtime traces pipeline: the function did not run (`exp_mark.vrl`). `abort` does not drop a record. It logs a node error and passes the original through. A new pipeline also needs a few seconds to reach the ingest cache before it applies.

What works is a pipeline that copies each record down several branches. `in -> out` keeps every span once. `in` then goes to a condition (`gen_ai_output_messages contains tool_calls`), then to the functions `tool_call_0`..`tool_call_7`, then to a condition (`gen_ai_operation_name = execute_tool`), then to `out`. Function i turns tool call i of the chat span into an `execute_tool` row: same trace, span id md5(chat span id + call id) cut to 16 hex, parent set to the chat span, start and end at the chat span's end, duration 0, `gen_ai_tool_name`, `gen_ai_tool_call_id`, the session id and the agent name, and no tokens, cost, model or messages. A span with fewer calls passes the function unchanged, and the second condition drops it.

Results: a 2-call reply gave 2 rows (viking_search, viking_read), a reply with no calls gave none, and a 10-call reply gave 8 (capped by the branch count). Chat and root spans were each kept once, tokens were not doubled (session total 40), and span ids did not clash. The session list still shows 3 traces. Session details lists the same 3 traces, and their spans hold 10 `execute_tool` rows, which is the count the Session view KPI and Tool Hotspots compute.

This settles R2. Limits: the count is tools the model asked for, not tools that ran. A reply with more than 8 calls counts 8. Only spans ingested after the pipeline exists get rows. The browser UI was not opened: the check replays the UI's own rule from spike 1 on the spans of the session's traces.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/run.sh`, which the command used
- `files/spike_branches.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/spike_branches.py`, which the command used
- `files/spike_pipeline.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/spike_pipeline.py`, which the command used
- `files/tool_call.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/tool_call.vrl`, which the command used
- `files/exp.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp.py`, which the command used
- `files/exp_mark.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp_mark.vrl`, which the command used
- `files/exp_arr.vrl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/exp_arr.vrl`, which the command used
