---
type: spike
title: Spike hermes-shortcuts-memos-maps/2
description: Can the session Hermes runs in use the shortcuts command, and is the Voice Memos folder closed without Full Disk Access?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:29:19+00:00'
slug: hermes-shortcuts-memos-maps
n: 2
outcome_written: true
---

# Spike hermes-shortcuts-memos-maps/2

Can the session Hermes runs in use the shortcuts command, and is the Voice Memos folder closed without Full Disk Access?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/scspike.sh
```

## Outcome

Hermes's gateway has the same session id as the operator's login session, and a program in that session can list shortcuts (exit 0; there are none yet). So a server that Hermes starts can call `shortcuts` directly. From a system daemon the same call fails: "Couldn't communicate with a helper application".

The Voice Memos folder answers "Operation not permitted" to a program without Full Disk Access, so MacTools must read it, and its tool must name that step.

Not tried: running a real shortcut, because the operator has not added one, and reading a real recording.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/scspike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/scspike.sh`, which the command used
