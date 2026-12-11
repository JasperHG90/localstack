---
type: spike
title: Spike openobserve-bifrost-llm/9
description: after otel-postgres took 128 MB on jetson-orin-nano (1027 MB left, minus the watcher's 32 MB), does o2-ai v1.2.0 with the plan's env still run a question and an AutoInvestigate under a hard 990 MiB cap, with no OOM kill?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:42:10+00:00'
slug: openobserve-bifrost-llm
n: 9
outcome_written: true
---

# Spike openobserve-bifrost-llm/9

after otel-postgres took 128 MB on jetson-orin-nano (1027 MB left, minus the watcher's 32 MB), does o2-ai v1.2.0 with the plan's env still run a question and an AutoInvestigate under a hard 990 MiB cap, with no OOM kill?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py --cap 990 --cpu 1000 --env O2_OPENCODE_GUARD_BANNER_TIMEOUT=300
```

## Outcome

Yes, 12/12, same harness and env as spike 8 with the cap at 990 MiB. Peak anon 894 MiB, no `oom_kill`, still running after startup, one question and one AutoInvestigate run. The peak follows the cap (920 under 1100 in spike 8), which fits opencode's runtime sizing its heap from the cgroup limit.
Why it ran: the `otel-postgres` job (ticket openobserve-databases-metrics) landed on jetson-orin-nano at 128 MB while this ticket was building. Live Prometheus now: jetson 1027 MB and 5268 MHz unallocated (firebat still 0 MHz, orangepi4a 40 MB). 1100 no longer fits. 990 leaves 37 MB for the 32 MB openobserve-watcher batch job.
Everything else matched spike 8: no license key and AI on, question and `sre-rca` through the gateway with body model `ollama/deepseek-v4.1-flash`, 401 without the secret, egress only to the gateway, OpenObserve, loopback and `registry.npmjs.org`.
Limits as in spike 8: a fake gateway, so real model replies may push the peak higher; a faster host than jetson. A 96 MiB margin is thin, so an OOM kill on jetson is the first thing to check if the agent restarts.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_r134.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py`, which the command used
- `files/fakegw.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/fakegw.py`, which the command used
