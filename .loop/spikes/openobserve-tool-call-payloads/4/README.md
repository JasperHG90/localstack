---
type: spike
title: Spike openobserve-tool-call-payloads/4
description: 'Performance gate on a local production image capped at prod''s 1536 MB: does the tail-only pairing SQL stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:46:37+00:00'
slug: openobserve-tool-call-payloads
n: 4
outcome_written: true
---

# Spike openobserve-tool-call-payloads/4

Performance gate on a local production image capped at prod's 1536 MB: does the tail-only pairing SQL stay under 5 s per one-minute window over the busiest real hour plus a 1 MB-history span, with peak memory well under the cap?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py /tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql /tmp/claude-1000/s/982613833943/scratchpad/export/busy-hour.jsonl
```

## Outcome

Speed passes, pairing fails, so this is superseded by spike 5. This run was on a local production image capped at prod's 1536 MB, never on prod. It loaded the busiest real hour (2026-12-11 18:00Z, 550 chat spans, 116 MB, exported to the scratchpad only) plus one invented span with a 1 MB history.

The tail-only SQL finds the last `{"role":"assistant"` with `strpos(reverse(...))` and parses only `[` plus that tail. It took 10 to 51 ms per one-minute window.

But it paired 0 of the 276 real results; only the invented span paired. Counting each step showed why: 278 calls and 278 results, but Claude Code's echoed `tool_calls` ids start `fc_`, and the matching results' `tool_call_id` start `call_`. They never match, while Hermes ids do (the coordinator checked 12 of 12). The 0 rows prod returned in spike 3 have the same cause. (Peak memory did not read here: the container has no `memory.peak`; spike 5 samples `docker stats`.)

Near-miss lesson, recorded at the coordinator's request: spike 3 ran an unproven query against prod, a query that grows with the square of the history, and OOM-killed OpenObserve once (21:37Z, about 30 s down, about 5 embark spans lost in that 30 s bucket, openviking steady). From then on, performance work runs on the local image with exported data, and prod sees only the applied pipeline.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/localperf.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/localperf.py`, which the command used
- `files/tool_calls.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql`, which the command used
