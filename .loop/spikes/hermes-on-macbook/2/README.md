---
type: spike
title: Spike hermes-on-macbook/2
description: Can pf on the MacBook admit only a named address to Hermes's ports without touching ssh or the stock pf.conf?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:47:16+00:00'
slug: hermes-on-macbook
n: 2
outcome_written: true
---

# Spike hermes-on-macbook/2

Can pf on the MacBook admit only a named address to Hermes's ports without touching ssh or the stock pf.conf?

The command exited 0:

```
sleep 5; bash /tmp/claude-1000/s/239563633393/scratchpad/rig/pf.sh
```

## Outcome

Yes. Rules loaded in the anchor `com.apple/250.hermes`, which the stock pf.conf already evaluates, let radxa reach the one port it was allowed (200) and refused it the other. This devcontainer was refused both. Loopback on the Mac kept working, and so did ssh. `pfctl -E` turned pf on, which macOS leaves off.

Not shown: that the rules come back after a reboot. They need a LaunchDaemon for that. Settles the part of R2 about who can reach the ports. The traffic itself is plain HTTP on the LAN.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/pf.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/pf.sh`, which the command used
