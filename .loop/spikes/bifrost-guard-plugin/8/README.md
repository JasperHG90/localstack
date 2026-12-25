---
type: spike
title: Spike bifrost-guard-plugin/8
description: How often do the final patterns, with the new Google, AWS and Slack formats, match stored traffic and the prompt sample?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T19:04:02+00:00'
slug: bifrost-guard-plugin
n: 8
outcome_written: true
---

# Spike bifrost-guard-plugin/8

How often do the final patterns, with the new Google, AWS and Slack formats, match stored traffic and the prompt sample?

The command exited 0:

```
PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-1000/s/970455183487/scratchpad/recount2/recount.py
```

## Outcome

The final set of spike 7 matches almost nothing in stored traffic, the same result as spikes 4 and 6, so the guard can start as `mask`. The new Google, AWS and Slack formats matched nothing.

- Spike 2's 214 real prompts and replies: no match.
- Tool calls: 2,139, of them 2,075 from Hermes. No argument matched. One result held a JWT.
- Whole prompts: none of Claude Code's 731 matched. 4 of Hermes's 2,488 held a JWT, the same one each time. 2 of OpenViking's 4,042 matched, one GitHub-shaped and one Tailscale-shaped. Whether any of these is a live secret was not checked.

Limits: only the first match per pattern in a row is counted. Claude Code's prompts run from 10 to 13 December only. 2,070 prompts of other callers and 201 of OpenViking's hold no text in the trace. The count shows matches, so it cannot show a secret in a format the patterns do not know.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/recount.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount2/recount.py`, which the command used
- `files/oo.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount2/oo.py`, which the command used
- `files/patterns.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/recount2/patterns.json`, which the command used
