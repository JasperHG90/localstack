---
type: spike
title: Spike hermes-on-macbook/1
description: Do Hermes 0.23.4, voice through whisper.cpp, the OpenViking plugin, the dashboard and the gateway run natively on the Intel MacBook?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:42:39+00:00'
slug: hermes-on-macbook
n: 1
outcome_written: false
---

# Spike hermes-on-macbook/1

Do Hermes 0.23.4, voice through whisper.cpp, the OpenViking plugin, the dashboard and the gateway run natively on the Intel MacBook?

The command exited 0:

```
sleep 5; ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 'bash hermes-rig/native.sh'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/native.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/native.sh`, which the command used
- `files/rig.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/rig.sh`, which the command used
