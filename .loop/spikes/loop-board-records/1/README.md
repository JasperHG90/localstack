---
type: spike
title: Spike loop-board-records/1
description: Can an issue body listing every record be built for all tickets on the real ledger, packed ones included, within GitHub's length limit, with no dead file links and without the operator's email?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T18:20:04+00:00'
slug: loop-board-records
n: 1
outcome_written: true
---

# Spike loop-board-records/1

Can an issue body listing every record be built for all tickets on the real ledger, packed ones included, within GitHub's length limit, with no dead file links and without the operator's email?

The command exited 0:

```
S=/tmp/claude-1000/s/467835705317/scratchpad/records; uv run -q --project cli python $S/render.py $S/spk $S/ledger && uv run -q --project cli python $S/probe.py $S/spk $S/ledger
```

## Outcome

Settles the risk. All 171 tickets on the ledger rendered, the 84 packed ones and one without a plan included. The longest body is 7,747 characters against GitHub's limit of 65,536. No link points at a file missing from the ledger. The operator's email is in none of them: the three email-like strings are lab service accounts already named in plan or spike text. No live @ mention is left.

Of 132 linked commits, 131 open on GitHub, though 58 of them are not on main. The one that does not is docs-staleness-fix (281a7e4fa); its link will lead to a 404.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/render.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/render.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/probe.py`, which the command used
- `files/loop_board_sync.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/loop_board_sync.py`, which the command used
