---
type: spike
title: Spike ov-sync-consumer-catchup-loop/3
description: 'on OpenViking v0.5.6-2, is the folder D/name a reliable sign that an add resource {to: D/name, wait: true} was accepted: listed as a dir after add, absent for empty files, replaced (not nested) on re-add, gone or a file-less ghost after recursive delete, and never partial when the client drops the add mid-way?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:01:44+00:00'
slug: ov-sync-consumer-catchup-loop
n: 3
outcome_written: true
---

# Spike ov-sync-consumer-catchup-loop/3

on OpenViking v0.5.6-2, is the folder D/name a reliable sign that an add resource {to: D/name, wait: true} was accepted: listed as a dir after add, absent for empty files, replaced (not nested) on re-add, gone or a file-less ghost after recursive delete, and never partial when the client drops the add mid-way?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/spike.sh
```

## Outcome

Exit 0 on local v0.5.6-2 (oidc, SeaweedFS, pgvector, stub models). Run once, one sample per type. The listing can tell that a key was accepted, but only if the test is "D/name holds at least one file at any depth". "`ls D` lists D/name as a dir" is not enough.
P1: after add returned 200 (0.8 to 1.6 s), pdf, html, csv, drawio, big.png and small.png were each listed in `ls D` as `{"uri": ".../D/<name>", "size": 0, "isDir": true, ...}`, and each D/name was non-empty. P2: empty .png and .csv got 400 INVALID_ARGUMENT and no D/name entry. P3: a second add of changed bytes to the same `to` replaced the files in place. small.png, data.csv and page.html kept the same entry names, held only the v2 content and nothing nested.
P4: recursive DELETE (200) never removes D/name from `ls D`, even after 5 s (the ghost ADR 0030 describes). For doc.pdf and small.png the ghost is ls-empty. For big.png it still lists an empty `tiles/` dir, so a ghost is a folder with no files at any depth, and `ls D/name == []` is not the test.
P5: with each model call slowed to 1 s, the client dropped big.png's add at 1.0 s. OpenViking still finished: payload files were listed at +1.0 s, the dotfile summaries arrived by +4.8 s, and the tree matched a full add (7.7 s). An in-flight add already shows files, so a catch-up that runs during an add counts it accepted early. A dropped add was never left partial.
Settles risk 1, as long as the plan changes "listed as a directory" to "has a file somewhere under D/name".

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl2/mkconf.py`, which the command used
