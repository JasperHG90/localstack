---
type: spike
title: Spike macbook-node/4
description: Does a container in the VM reach the Mac on port 1934 every time while something listens there, and never on 1935?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T13:04:02+00:00'
slug: macbook-node
n: 4
outcome_written: true
---

# Spike macbook-node/4

Does a container in the VM reach the Mac on port 1934 every time while something listens there, and never on 1935?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/draft/spike/port1934.sh
```

## Outcome

Yes. With one fresh listener on each port, a container reached 1934 ten times out of ten and 1935 never. It explains the one `blocked Mac 1934` in macbook-node/3. Together with macbook-node/2 and macbook-node/3 it settles R3 and R4.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/port1934.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/port1934.sh`, which the command used
