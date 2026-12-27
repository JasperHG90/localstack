---
type: spike
title: Spike loop-board-sync/1
description: Can a classic token with only the project scope add this public repository's issue to a private board the operator's account owns?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:01:23+00:00'
slug: loop-board-sync
n: 1
outcome_written: true
---

# Spike loop-board-sync/1

Can a classic token with only the project scope add this public repository's issue to a private board the operator's account owns?

The command exited 1:

```
bash /tmp/claude-1000/s/467835705317/scratchpad/board_spike.sh
```

## Outcome

Yes. The token's only scope is `project`. It created a private board (number 3, "localstack loop") on the operator's account and added issue #16 to it.

The script exited 1 because it listed the board's items right after the add and got an empty list. A read-only query with the same token shortly after returned the issue with its number and title, so the empty list was GitHub's delay, not a missing permission.

This settles the risk: the two-token split works. It also rules out reading the board straight after a write to confirm it. The sync must use the item id that the add returns.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/board_spike.sh`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/board_spike.sh`, which the command used
