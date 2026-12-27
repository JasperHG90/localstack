---
type: spike
title: Spike loop-board-sync/2
description: Does an issue added to the private user-owned board with a project-only token appear on it once GitHub's listing delay is waited out?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:02:17+00:00'
slug: loop-board-sync
n: 2
outcome_written: true
---

# Spike loop-board-sync/2

Does an issue added to the private user-owned board with a project-only token appear on it once GitHub's listing delay is waited out?

The command exited 0:

```
bash /tmp/claude-1000/s/467835705317/scratchpad/board_spike2.sh
```

## Outcome

Yes. With only the `project` scope, the script removed issue #16 from board 3, added it again and saw it listed on the second read, three seconds later. Spike 1 failed only because it read the board once, right after the add. The risk is settled.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/board_spike2.sh`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/board_spike2.sh`, which the command used
