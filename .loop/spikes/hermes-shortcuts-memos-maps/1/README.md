---
type: spike
title: Spike hermes-shortcuts-memos-maps/1
description: Does MapKit find places and give travel times, public transport included, to a program without a window?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:20:46+00:00'
slug: hermes-shortcuts-memos-maps
n: 1
outcome_written: true
---

# Spike hermes-shortcuts-memos-maps/1

Does MapKit find places and give travel times, public transport included, to a program without a window?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/mapspike.sh
```

## Outcome

R1 settled. A program without a window, started over ssh, found both landmarks and got time and distance by car, on foot, by bicycle and by public transport. It asked for no permission.

A made-up address also gave a place, so the tool must return the name and address it matched for both ends, and Hermes must show them. It has not been tried from the server that MacTools starts, and not how many requests Apple allows.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/mapspike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mapspike.sh`, which the command used
