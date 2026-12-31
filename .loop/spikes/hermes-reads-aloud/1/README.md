---
type: spike
title: Spike hermes-reads-aloud/1
description: Does the shortcut Say on the Mac speak a text of about 6000 characters without stopping, and does it fall silent when the shortcuts program is interrupted?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:49:13+00:00'
slug: hermes-reads-aloud
n: 1
outcome_written: true
---

# Spike hermes-reads-aloud/1

Does the shortcut Say on the Mac speak a text of about 6000 characters without stopping, and does it fall silent when the shortcuts program is interrupted?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/long-spike.sh
```

## Outcome

Ran the installed shortcut on the Mac, muted, with an invented text of 5931 characters.

- It spoke for the whole 30 seconds of the check. The speaker was off once for 0.03 seconds, two seconds in, and no audio deadline was missed.
- After the program was interrupted, the speaker went off within about two seconds.

This settles R1 for taking and stopping a long text. Not covered: a long text to its very end, which takes several minutes. That belongs to O1's check on the Mac.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/long-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/long-spike.sh`, which the command used
