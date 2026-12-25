---
type: spike
title: Spike openobserve-tool-call-payloads/2
description: On prod, which shapes do the last assistant tool_calls and the tool results after it take in chat spans from Hermes, Claude Code and unnamed callers (structure only)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:32:27+00:00'
slug: openobserve-tool-call-payloads
n: 2
outcome_written: true
---

# Spike openobserve-tool-call-payloads/2

On prod, which shapes do the last assistant tool_calls and the tool results after it take in chat spans from Hermes, Claude Code and unnamed callers (structure only)?

The command exited 0:

```
eval "$(localstack env)" >/dev/null && /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/shapes_all.sh
```

## Outcome

Settles risk 2 (message shapes), structure only. Over 7 days, 1258 chat spans carried tool results: Hermes 707, Claude Code (`jasper-laptop-cc`) 325, unnamed callers 222, OpenObserve's own agent 4 (none of the latter's newest spans ended on a tool call).

Bifrost writes one shape for every caller. The last assistant message has `tool_calls: [{id, type, name, args}]`, where `args` is a string, sometimes with `reasoning` and `reasoning_details` beside it. Each result after it is `{role: tool, content: <string>, tool_call_id}`. In every sampled span the number of results after the last assistant message equals the number of calls in it (1 to 3). Claude Code sometimes adds a `role: user` message after its tool result, so the SQL must pick the tool messages after the last assistant message, not assume that every message after it is a tool result. No `function.arguments` or `arguments` key appeared; the SQL still falls back to them.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/shapes_all.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/shapes_all.sh`, which the command used
- `files/shapes.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/shapes.sh`, which the command used
- `files/o2q.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/o2q.sh`, which the command used
