---
type: spike
title: Spike openobserve-tool-call-payloads/6
description: How often does the same tool-call tail (last assistant calls plus results) reach OpenObserve in more than one chat span, per agent, over 7 days (counted locally on a plain export)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:51:33+00:00'
slug: openobserve-tool-call-payloads
n: 6
outcome_written: true
---

# Spike openobserve-tool-call-payloads/6

How often does the same tool-call tail (last assistant calls plus results) reach OpenObserve in more than one chat span, per agent, over 7 days (counted locally on a plain export)?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/dups.py /tmp/claude-1000/s/982613833943/scratchpad/export/week-tool-results.jsonl
```

## Outcome

Settles risk 4 (a repeated tail counted twice) as a known limit. The data was a plain, paged export of the 7 days of chat spans with tool results: 1258 spans, 260 MB, scratchpad only, with no parsing on the server. The counting ran locally.

Same session, same last-assistant calls and same results, in more than one span:

- Hermes: 1 tail in 664 spans gives 1 extra row out of 944 results.
- Unnamed callers: 3 tails in 222 spans give 4 extra rows out of 284.
- Claude Code: 0 in 308.

In total, 5 extra rows out of 1541 (0.3%). A per-window dedup could not catch a repeat in a later window anyway, so the plan accepts it and the docs say so. The live check still demands that no call id appears twice in the checked session.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dups.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/dups.py`, which the command used
- `files/export_week.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/export_week.sh`, which the command used
