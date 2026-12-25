---
type: spike
title: Spike openobserve-tool-call-payloads/5
description: 'Performance gate, local production image capped at 1536 MB: does the tail-only SQL that pairs by id, else by position, stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap, and how many rows does it give?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:46:40+00:00'
slug: openobserve-tool-call-payloads
n: 5
outcome_written: true
---

# Spike openobserve-tool-call-payloads/5

Performance gate, local production image capped at 1536 MB: does the tail-only SQL that pairs by id, else by position, stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap, and how many rows does it give?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py /tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql /tmp/claude-1000/s/982613833943/scratchpad/export/busy-hour.jsonl
```

## Outcome

Settles risk 3 (performance) and the pairing. This was a local production image capped at prod's 1536 MB: the busiest real hour (550 chat spans, 278 with tool results, 116 MB, exported to the scratchpad only) plus one invented span with a 1 MB history.

- The SQL cuts `gen_ai_input_messages` down to its last assistant message and what follows it, using string functions on the reversed text, before anything is parsed or unnested. No row ever carries the whole history.
- It pairs each result with its call by id. In a span where no id matches (Claude Code's `fc_` call ids against `call_` result ids), it pairs the k-th tool message after the assistant message with the k-th call. A local fixture checked both paths: matching ids in reversed result order pair by id, and mismatched ids pair by position.
- **Speed:** the slowest one-minute window took 130 ms (gate: 5 s). The 1 MB span alone took 46 ms and gave its 2 rows.
- **Memory:** about 593 MB after loading the data, peak 706 MB of 1536 during the queries (sampled with `docker stats`), and no restart or OOM.
- **Rows:** 278 in total, one for each of the 276 real results plus the 2 invented ones.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/localperf.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py`, which the command used
- `files/tool_calls.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql`, which the command used
