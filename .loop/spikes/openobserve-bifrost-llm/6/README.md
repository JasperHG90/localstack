---
type: spike
title: Spike openobserve-bifrost-llm/6
description: does ghcr.io/openobserve/o2-ai v1.2.0 have an arm64 build, pull anonymously, and fit in orangepi4a's unallocated Nomad memory beside OpenObserve's 1536 MB?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:06:30+00:00'
slug: openobserve-bifrost-llm
n: 6
outcome_written: true
---

# Spike openobserve-bifrost-llm/6

does ghcr.io/openobserve/o2-ai v1.2.0 have an arm64 build, pull anonymously, and fit in orangepi4a's unallocated Nomad memory beside OpenObserve's 1536 MB?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r1/o2ai_r1.py
```

## Outcome

Arm64 and anonymous pull hold. The memory part fails on orangepi4a, so R1 is real. Tag `v1.2.0` has linux/arm64 at `sha256:9e39b64207a92ab83a42d7ac8041b23d6146d6a1b7b923d999b42ae58d81c780` (25 layers, 586 MiB compressed, about 3.1 GiB unpacked). An anonymous ghcr token reads the index and its blobs (HTTP 200).
Measured natively on an arm64 Docker host (no emulation) under a 1536m cap, with only `O2_TOOL_API_URL` set and no LLM or OpenObserve behind it: ready after 106 s, peak anon 1202 MiB during opencode's bootstrap, idle anon 676 MiB, no OOM. Live Prometheus: orangepi4a has **40 MB** of unallocated Nomad memory (OS MemAvailable 1793 MiB). The other nodes: firebat 9115, jetson-orin-nano 1155, radxa-dragon-q6a 406, ubuntu 8 MB. Only firebat has room for the peak. jetson-orin-nano could take a ~700 MB reservation with a higher `memory_max`.
Startup traps for the plan: the agent needs `seccomp=unconfined` for bubblewrap. With Docker's default seccomp and the default 90 s `O2_OPENCODE_GUARD_BANNER_TIMEOUT`, it refused to start. Without a memory cap, opencode (Bun) grew to 9.6 GB RSS in about 100 s, so the job needs a hard limit. `opencode-sandbox@0.3.0` is not in the image, so opencode may fetch it from npm at start (not checked here, relevant to R4).
Limits: one run with no agent traffic, so real chat turns will add to these numbers. A faster host than orangepi4a, so startup will be slower there.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_r1.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r1/o2ai_r1.py`, which the command used
