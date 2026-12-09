---
type: spike
title: Spike openobserve-infra-views/7
description: does the OTel Collector contrib 0.166.0 image (multi-arch digest, uid 10001, host network, / ro at /hostfs) with only hostmetrics report the host's memory total, filesystems and interfaces, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:06:02+00:00'
slug: openobserve-infra-views
n: 7
outcome_written: false
---

# Spike openobserve-infra-views/7

does the OTel Collector contrib 0.166.0 image (multi-arch digest, uid 10001, host network, / ro at /hostfs) with only hostmetrics report the host's memory total, filesystems and interfaces, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
