---
type: spike
title: Spike hermes-down-alert/3
description: Does Hermes fill in and submit a public web form unaided, with the values received by the page?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:42:54+00:00'
slug: hermes-down-alert
n: 3
outcome_written: true
---

# Spike hermes-down-alert/3

Does Hermes fill in and submit a public web form unaided, with the values received by the page?

The command exited 0:

```
printf '%s' 'Fill in the form at https://httpbin.org/forms/post with customer name "Test Person", pizza size medium and comments "copper lantern 8823", submit it, and show me only the "form" part of the JSON that the page returned.' | bash /tmp/claude-1000/s/239563633393/scratchpad/ask.sh
```

## Outcome

Live record for r5, second half. Asked only to fill in and submit the form, with no interpreter, browser or library named, Hermes returned what the page received: the name, the size and the comment it was given. The job ran with the new line in SOUL.md.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/ask.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/ask.sh`, which the command used
