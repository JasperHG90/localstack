---
type: spike
title: Spike hermes-on-macbook/5
description: 'Second try of spike 4, whose key was refused: can a restricted ssh tunnel keep the webhook and A2A on loopback at both ends?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:53:39+00:00'
slug: hermes-on-macbook
n: 5
outcome_written: true
---

# Spike hermes-on-macbook/5

Second try of spike 4, whose key was refused: can a restricted ssh tunnel keep the webhook and A2A on loopback at both ends?

The command exited 0:

```
sleep 4; bash /tmp/claude-1000/s/239563633393/scratchpad/rig/tunnel.sh
```

## Outcome

Yes. The Mac opened an ssh connection to radxa that listens on radxa's loopback and carries calls to the Mac's loopback. radxa got 200 through it, and another LAN device got nothing on either machine. The key, limited with `restrict,port-forwarding,permitlisten`, could not open a shell or another listener. A second listener on a port in use is refused with ExitOnForwardFailure.

So the A2A and webhook listeners stay on loopback, encrypted in between, as ADR 0075 asks, and agentgateway's config does not change. Not shown: that it reconnects by itself after radxa or the Mac restarts.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tunnel.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/tunnel.sh`, which the command used
