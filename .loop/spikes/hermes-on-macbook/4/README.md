---
type: spike
title: Spike hermes-on-macbook/4
description: Can a restricted ssh tunnel keep the webhook and A2A on loopback at both ends, and does the sandbox reach a proxy bound to the Mac's loopback?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:53:37+00:00'
slug: hermes-on-macbook
n: 4
outcome_written: true
---

# Spike hermes-on-macbook/4

Can a restricted ssh tunnel keep the webhook and A2A on loopback at both ends, and does the sandbox reach a proxy bound to the Mac's loopback?

The command exited 0:

```
sleep 3; bash /tmp/claude-1000/s/239563633393/scratchpad/rig/tunnel.sh
```

## Outcome

Half void. The key was refused because `permitopen="none"` is not valid in authorized_keys, so nothing here says anything about the tunnel. spike 5 repeats it. The last line does count: a container in the VM reached a Mac listener bound to 127.0.0.1 through 192.168.5.2:1934, so the OpenViking proxy can stay on loopback. `files/runtime.sh` is the script of spike 3.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tunnel.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/tunnel.sh`, which the command used
- `files/runtime.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/runtime.sh`, which the command used
