---
type: spike
title: Spike openobserve-tool-call-payloads/5
description: 'Performance gate, local production image capped at 1536 MB: does the tail-only SQL that pairs by id, else by position, stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap, and how many rows does it give?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:46:22+00:00'
slug: openobserve-tool-call-payloads
n: 5
outcome_written: false
---

# Spike openobserve-tool-call-payloads/5

Performance gate, local production image capped at 1536 MB: does the tail-only SQL that pairs by id, else by position, stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap, and how many rows does it give?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py /tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql /tmp/claude-1000/s/982613833943/scratchpad/export/busy-hour.jsonl
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/localperf.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py`, which the command used
- `files/tool_calls.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql`, which the command used
