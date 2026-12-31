---
type: spike
title: Spike hermes-shortcuts-memos-maps/3
description: How long does speech to text take on the Mac for about ten minutes of speech, and how much text comes out?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:33:37+00:00'
slug: hermes-shortcuts-memos-maps
n: 3
outcome_written: true
---

# Spike hermes-shortcuts-memos-maps/3

How long does speech to text take on the Mac for about ten minutes of speech, and how much text comes out?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/speech.sh
```

## Outcome

374 seconds of computer-made speech took 20 seconds and gave 6,426 characters, with every one of 25 sentences found. By that rate 15 minutes takes about 50 seconds and gives about 15,500 characters, inside both the 300 seconds Hermes waits for a tool and the server's cut at 20,000 characters. An hour in one call would be about 190 seconds and 62,000 characters, so it would be cut.

So the tool reads a recording in parts of 15 minutes. The longer times are worked out, not measured, and a real voice may give more or less text.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/speech.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/speech.sh`, which the command used
