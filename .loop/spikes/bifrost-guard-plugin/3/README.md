---
type: spike
title: Spike bifrost-guard-plugin/3
description: Do the corrected BSN and private-key patterns keep tool arguments valid JSON on agentgateway 1.8.1?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T09:28:21+00:00'
slug: bifrost-guard-plugin
n: 3
outcome_written: true
---

# Spike bifrost-guard-plugin/3

Do the corrected BSN and private-key patterns keep tool arguments valid JSON on agentgateway 1.8.1?

The command exited 0:

```
python3 /tmp/claude-1000/s/970455183487/scratchpad/spike/arguments.py
```

## Outcome

Settles it: with the corrected patterns, all 17 argument strings tried were still valid JSON after masking, on chat completions and on responses.

The plan review found that the BSN pattern of spike 1 matched across quotes, so `{"bsn": "123456789"}` became `{"<masked>"}`. Both the BSN and the private-key pattern now stop at a double quote.

The price: a BSN that is alone in a JSON field passes unmasked, and so does a private key whose first and last lines are in different fields. A rerun of the count from spike 2 with these patterns still found no BSN or private key in the real texts or in this repository's files.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/arguments.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/spike/arguments.py`, which the command used
- `files/upstream.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/spike/upstream.py`, which the command used
