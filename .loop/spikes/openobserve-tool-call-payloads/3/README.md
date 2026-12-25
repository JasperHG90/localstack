---
type: spike
title: Spike openobserve-tool-call-payloads/3
description: 'Performance gate: on prod, how long does the pairing SQL take per one-minute window over the busiest hour of the last 7 days (must stay under 5 s)?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:38:19+00:00'
slug: openobserve-tool-call-payloads
n: 3
outcome_written: true
---

# Spike openobserve-tool-call-payloads/3

Performance gate: on prod, how long does the pairing SQL take per one-minute window over the busiest hour of the last 7 days (must stay under 5 s)?

The command exited 52:

```
eval "$(localstack env)" >/dev/null && /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/perf.sh /tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql
```

## Outcome

Fails the performance gate, and it broke prod. The busiest hour of the last 7 days was 2026-12-11 18:00 UTC: 277 chat spans with tool results, 50.6 MB of input messages. The first pairing SQL numbered every message with `unnest(range(...))` while carrying the whole message array on every numbered row, which makes memory grow with the square of the history length. Per one-minute window it took 0.2 to 2.3 s for the first 9 minutes, then 3.3, 6.2, 5.1, 8.4, 9.4, 19.2, 28.7, 45.4 and 70.2 s, and in minute 19 the OOM killer killed OpenObserve (exit 137). It restarted within about 30 s (healthz 200 at 21:37:58Z). It also returned 0 rows in every window, so its pairing did not work on prod data either.

So the SQL must not parse or number the whole history. The next candidate (spike 4) finds the last assistant message with string functions on the reversed text, cuts the array down to that message and what follows, and parses only that tail.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/perf.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/perf.sh`, which the command used
- `files/tool_calls.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/draft2/tool_calls.sql`, which the command used
- `files/o2q.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/o2q.sh`, which the command used
