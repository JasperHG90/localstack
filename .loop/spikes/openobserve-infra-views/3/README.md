---
type: spike
title: Spike openobserve-infra-views/3
description: do host metrics scraped by Alloy v1.19.2 in a host-network container with / bound read-only at /hostfs describe the host (memory, filesystems, interfaces, name) rather than the container, and land in OpenObserve Enterprise v1.2.0 over OTLP/HTTP with an org ingestion token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:41:19+00:00'
slug: openobserve-infra-views
n: 3
outcome_written: false
---

# Spike openobserve-infra-views/3

do host metrics scraped by Alloy v1.19.2 in a host-network container with / bound read-only at /hostfs describe the host (memory, filesystems, interfaces, name) rather than the container, and land in OpenObserve Enterprise v1.2.0 over OTLP/HTTP with an org ingestion token?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-infra-r13/r3_hostview.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_hostview.py`: a copy of `/tmp/claude-1000/spike-infra-r13/r3_hostview.py`, which the command used
