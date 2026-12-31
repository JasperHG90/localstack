---
type: spike
title: Spike hermes-reads-aloud/2
description: Does the shortcut Say on the Mac speak a text of about 6000 characters to its very end?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:14:02+00:00'
slug: hermes-reads-aloud
n: 2
outcome_written: true
---

# Spike hermes-reads-aloud/2

Does the shortcut Say on the Mac speak a text of about 6000 characters to its very end?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/full-spike.sh
```

## Outcome

Ran the installed shortcut on the Mac, muted, with an invented text of 5931 characters in 90 sentences, and let it finish.

- The program ended with exit 0 after 343 seconds. The speaker was on for 339 of them, off once for 0.02 seconds after two seconds, and no audio deadline was missed.
- `say` needs 385 seconds for the same text, with another voice. Spike 3 shows that Siri's voice needs about 37 seconds for ten of the sentences, so about 330 for ninety. The run therefore did not stop early.

This settles R1: one run speaks a text of 6000 characters to its end. Nobody listened, because the Mac was muted.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/full-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/full-spike.sh`, which the command used
