---
type: spike
title: Spike ship-keeps-the-operators-comments/1
description: Does a webhook run of Hermes 1.1.2 with one custom provider and no fallback_model survive 15 seconds of 503 from its model in the middle, and finish?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T20:23:48+00:00'
slug: ship-keeps-the-operators-comments
n: 1
outcome_written: false
---

# Spike ship-keeps-the-operators-comments/1

Does a webhook run of Hermes 1.1.2 with one custom provider and no fallback_model survive 15 seconds of 503 from its model in the middle, and finish?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up && exec /var/tmp/spike-ship-r2/venv/bin/python /var/tmp/spike-ship-r1/outage.py /var/tmp/spike-ship-r2'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/outage.py`: a copy of `/var/tmp/spike-ship-r1/outage.py`, which the command used
