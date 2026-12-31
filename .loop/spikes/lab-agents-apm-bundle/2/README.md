---
type: spike
title: Spike lab-agents-apm-bundle/2
description: Do Hermes, the cluster maintainer and the diagnostician all answer the same SendMessage with the header A2A-Version 1.0?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:48:35+00:00'
slug: lab-agents-apm-bundle
n: 2
outcome_written: true
---

# Spike lab-agents-apm-bundle/2

Do Hermes, the cluster maintainer and the diagnostician all answer the same SendMessage with the header A2A-Version 1.0?

The command exited 0:

```
/tmp/claude-1000/s/599018174049/scratchpad/spike_a2a.sh
```

## Outcome

Settles the risk. With the operator's token, all three agents answered one request shape, header `A2A-Version: 1.0` included, with TASK_STATE_COMPLETED, a contextId and a text artifact. One script needs only a different address per agent. The run did not test continuing a conversation with the maintainer or the diagnostician.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_a2a.sh`: a copy of `/tmp/claude-1000/s/599018174049/scratchpad/spike_a2a.sh`, which the command used
