---
type: spike
title: Spike macbook-observability/2
description: 'On the live cluster: is the MacBook watched like every other node, and does applying the change again change nothing?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:45:08+00:00'
slug: macbook-observability
n: 2
outcome_written: true
---

# Spike macbook-observability/2

On the live cluster: is the MacBook watched like every other node, and does applying the change again change nothing?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/obsrec.sh
```

## Outcome

The record for r15.

- **Metrics:** `up` for both jobs, all 11 node metrics of Node Detail and Cluster Overview, and all 7 Nomad client metrics have series for hermes-macbook, in Prometheus and in OpenObserve. So do the six of the Hosts page.
- **Logs:** lines of the jobs hermes and hermes-runtime in `nomad`, and of the Nomad agent in `journal`. 159 lines have no `nomad_job`: Alloy's own, from its first seconds, before the list of allocations was read.
- **Traces:** one span sent to 127.0.0.1:4320 on the Mac was found.
- **Alerts:** none of the four node alerts matches hermes-macbook. NodeDiskLow matches orangepi4a, whose 47 MB log disk in memory is 93% full. This ticket did not cause that.
- **Series:** 2,577 are sent to OpenObserve, under the 3,000 of ADR 0048.
- **Again:** a second playbook run changed 0 on each host. A second plan, for the resources this ticket touches, has no change in infrastructure, and in applications only the resources that run on every apply. A plan of the whole infrastructure root needs a Google login that this machine lacks.
- **First start:** the job got its token about four minutes after Terraform made it. Alloy dropped the lines it read before that.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/obsrec.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/obsrec.sh`, which the command used
- `files/obslive.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/obslive.py`, which the command used
- `files/tf.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/tf.sh`, which the command used
