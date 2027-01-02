---
type: spike
title: Spike ship-keeps-the-operators-comments/1
description: Does a webhook run of Hermes 1.1.2 with one custom provider and no fallback_model survive 15 seconds of 503 from its model in the middle, and finish?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T20:24:16+00:00'
slug: ship-keeps-the-operators-comments
n: 1
outcome_written: true
---

# Spike ship-keeps-the-operators-comments/1

Does a webhook run of Hermes 1.1.2 with one custom provider and no fallback_model survive 15 seconds of 503 from its model in the middle, and finish?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up && exec /var/tmp/spike-ship-r2/venv/bin/python /var/tmp/spike-ship-r1/outage.py /var/tmp/spike-ship-r2'
```

## Outcome

Yes. The run started at the webhook route, in the profile `ship` without `fallback_model`. After its first tool call the model answered 503 for 15 s: 4 in a row, at 0.0 (twice), 2.5 and 7.5 s. Hermes then logged `auto-recovery cycle 1/5, retrying in 16s`, asked again at 23.3 s, made its second tool call and ended with `completed: true`. So the recovery cycles do apply to webhook runs.

Control: with a fallback that answers 400, the same outage ended the run at 3.3 s, after one tool call. Hermes moved to the fallback before its third try.

From the code, not run: the longest outage of plain 503s is about 4.4 to 5.4 minutes (261 to 324 s) for each model call. That is 6 rounds of 3 tries (6 to 9 s each) with waits of 15, 30, 60, 60 and 60 s, each up to 20% longer. A `Retry-After` header changes the waits. After the last cycle the run ends, so a longer outage still kills it. If the endpoint refuses connections, Hermes waits up to 360 minutes instead.

This settles R1 for short outages. Limits: one run of each setup, a stand-in model on loopback, a harmless local shell, and our guard plugin and MCP servers left out. The traceback in stderr is the stand-in's, from a request without `messages`. It did not affect the run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/outage.py`: a copy of `/var/tmp/spike-ship-r1/outage.py`, which the command used
