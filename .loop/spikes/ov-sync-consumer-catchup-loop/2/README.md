---
type: spike
title: Spike ov-sync-consumer-catchup-loop/2
description: 'on OpenViking v0.5.6-2, is the folder D/name a reliable sign that an add resource {to: D/name, wait: true} was accepted: listed as a dir after add, absent for empty files, replaced (not nested) on re-add, gone or an empty ghost after recursive delete, and never partial when the client drops the add mid-way?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:00:12+00:00'
slug: ov-sync-consumer-catchup-loop
n: 2
outcome_written: true
---

# Spike ov-sync-consumer-catchup-loop/2

on OpenViking v0.5.6-2, is the folder D/name a reliable sign that an add resource {to: D/name, wait: true} was accepted: listed as a dir after add, absent for empty files, replaced (not nested) on re-add, gone or an empty ghost after recursive delete, and never partial when the client drops the add mid-way?

The command exited 1:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/spike.sh
```

## Outcome

Exit 1, kept as a superseded run. P1, P2, P3 and P5 held (spike 3 repeats them). P4 failed only because this run judged a ghost by `ls D/name` being empty. After a recursive DELETE (200, estimated_deleted_count 9), `D/big.png` still lists an empty-looking `tiles/` dir, so a ghost from a tiled image is not ls-empty. doc.pdf and small.png left ls-empty ghosts, which is what ADR 0030 describes.
Spike 3 reruns this with P4 checking for files at any depth.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/mkconf.py`, which the command used
