---
type: spike
title: Spike bifrost-guard-plugin/4
description: How often do the guard's patterns match real tool output, tool arguments and prompts stored in OpenObserve, per caller?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T16:07:05+00:00'
slug: bifrost-guard-plugin
n: 4
outcome_written: true
---

# Spike bifrost-guard-plugin/4

How often do the guard's patterns match real tool output, tool arguments and prompts stored in OpenObserve, per caller?

The command exited 0:

```
PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-1000/s/970455183487/scratchpad/hits/hits.py
```

## Outcome

Real traffic almost never matches the patterns, so the guard can start as `mask`.

- Tool calls (first stored row 12 December 2026): 2,129 calls, 2,075 of them from Hermes. One result matched, a JWT in a page fetched by `web_extract`. No argument matched, so no stored call shows an agent passing on a key it had read.
- Whole prompts of every caller but Hermes: none of Claude Code's 731 matched (10 to 13 December). OpenViking's 3,945 had one GitHub-shaped and one Tailscale-shaped match. Whether those are real keys was not checked.

Limits: Claude Code's sample covers four days and stops on 13 December. 2,070 prompts of other callers and 191 of OpenViking's hold no text in the trace. Hermes's system and user messages were not scanned, only its tool calls. A separate count found a shortened key in 2 Hermes results, so something may already shorten some keys before the gateway, which would lower its count.

The patterns ran inside OpenObserve and only counts came back. Rerunning needs Vault read access to OpenObserve's root login.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/hits.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/hits/hits.py`, which the command used
- `files/oo.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/hits/oo.py`, which the command used
- `files/patterns.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/hits/patterns.json`, which the command used
