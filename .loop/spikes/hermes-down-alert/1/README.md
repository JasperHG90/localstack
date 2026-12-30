---
type: spike
title: Spike hermes-down-alert/1
description: Does Nomad's count of running allocations drop to zero when the MacBook is gone, and only briefly on a deployment?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:57:48+00:00'
slug: hermes-down-alert
n: 1
outcome_written: true
---

# Spike hermes-down-alert/1

Does Nomad's count of running allocations drop to zero when the MacBook is gone, and only briefly on a deployment?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/hermesdown.sh
```

## Outcome

Yes to both.

- **The Mac gone:** it rebooted at 17:19 UTC. In that sample Nomad's `heartbeat_active` went from 6 to 5, both jobs got one more `lost` and one `queued` allocation, and `running` was 0 for both. The pool `macbook` has one node, so the count can only go back to 1 when the Mac is back.
- **Jobs stopped:** at 17:04 both jobs were stopped on purpose, and `running` was 0 for 8 and 9 minutes, until they ran again.
- **Deployments:** the day's updates show 1 or 2 samples at 0. Waiting five minutes keeps them quiet.
- **Three groups count:** `hermes` has the groups `hermes` and `tunnel`, and `hermes-runtime` has `runtime`. Each has a series of its own, so a query that compares each series with 0 sees each of them. A sum per job would let `tunnel` hide a dead `hermes`.

The query in this run's output leaves out `tunnel`, which was a mistake. The lines about heartbeat, lost and queued come from a second look at the same Prometheus, not from this run's output. Not tried: pulling the power, where Nomad notices only after the missed heartbeats, so the alert comes a little later.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/hermesdown.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/hermesdown.sh`, which the command used
