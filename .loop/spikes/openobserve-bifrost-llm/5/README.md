---
type: spike
title: Spike openobserve-bifrost-llm/5
description: does ghcr.io/openobserve/o2-ai v1.2.0 have an arm64 build, pull anonymously, and fit in orangepi4a's unallocated Nomad memory beside OpenObserve's 1536 MB?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:06:35+00:00'
slug: openobserve-bifrost-llm
n: 5
outcome_written: true
---

# Spike openobserve-bifrost-llm/5

does ghcr.io/openobserve/o2-ai v1.2.0 have an arm64 build, pull anonymously, and fit in orangepi4a's unallocated Nomad memory beside OpenObserve's 1536 MB?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r1/o2ai_r1.py
```

## Outcome

Superseded by spike:openobserve-bifrost-llm/6. The registry checks passed: arm64 digest `sha256:9e39b642...`, anonymous blob HEAD 200. The memory sampler read `memory.current`, which counts page cache, so its "peak 1536 MiB" is just the cap filling with cache and does not measure the heap. The orangepi4a MemAvailable query had a quoting bug and crashed, which caused the exit 1. Unallocated Nomad memory printed fine: orangepi4a 40 MB. Do not cite this one.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_r1.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r1/o2ai_r1.py`, which the command used
