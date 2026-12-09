---
type: spike
title: Spike openobserve-infra-views/6
description: does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:26:56+00:00'
slug: openobserve-infra-views
n: 6
outcome_written: false
---

# Spike openobserve-infra-views/6

does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?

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
