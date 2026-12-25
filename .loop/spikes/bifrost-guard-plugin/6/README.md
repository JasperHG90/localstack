---
type: spike
title: Spike bifrost-guard-plugin/6
description: How often do the corrected patterns match stored tool calls and whole prompts in OpenObserve, per caller?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T18:51:10+00:00'
slug: bifrost-guard-plugin
n: 6
outcome_written: true
---

# Spike bifrost-guard-plugin/6

How often do the corrected patterns match stored tool calls and whole prompts in OpenObserve, per caller?

The command exited 0:

```
PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-1000/s/970455183487/scratchpad/recount/recount.py
```

## Outcome

Replaces the count in spike 4, whose patterns could not see a key right after an escaped newline. With the set from spike 5 the result is the same: almost no stored text matches, so the guard can start as `mask`.

- Tool calls: 2,139, of them 2,075 from Hermes. No argument matched. One result held a JWT.
- Whole prompts: none of Claude Code's 731 matched. 4 of Hermes's 2,488 held a JWT, the same one each time. 2 of OpenViking's 4,032 matched, one GitHub-shaped and one Tailscale-shaped. Whether any of these is a live secret was not checked.

Limits: only the first match per pattern in a row is counted. Claude Code's prompts run from 10 to 13 December only. 2,070 prompts of other callers and 200 of OpenViking's hold no text in the trace. A count in spike 4's session found a shortened key in 2 Hermes results, so something may shorten some keys before the gateway.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/recount.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount/recount.py`, which the command used
- `files/oo.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount/oo.py`, which the command used
- `files/patterns.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount/patterns.json`, which the command used
