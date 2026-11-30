---
type: spike
title: Spike ov-sync-consumer-catchup-loop/5
description: on OpenViking v0.5.6-2, does fs/ls (show_all_hidden, walked per folder) give payload files under D/name (pdf STEM.md, small png, big png tiles/preview/grid, csv) a modTime that is set by an add and moves forward when a changed add replaces them, at what resolution and timezone against the host clock, and does an identical re-add move it?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T22:17:44+00:00'
slug: ov-sync-consumer-catchup-loop
n: 5
outcome_written: true
---

# Spike ov-sync-consumer-catchup-loop/5

on OpenViking v0.5.6-2, does fs/ls (show_all_hidden, walked per folder) give payload files under D/name (pdf STEM.md, small png, big png tiles/preview/grid, csv) a modTime that is set by an add and moves forward when a changed add replaces them, at what resolution and timezone against the host clock, and does an identical re-add move it?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl5/spike.sh
```

## Outcome

Exit 0 on local v0.5.6-2, same host for client and server. Per type (pdf to doc.md, small png to D/name/name, big 5000x600 png to grid, preview and 3 tiles, csv to data.md): add v1, add changed v2, add v2 again. Before each add it waited for the second after the newest file, as the consumer does. Two full runs (a dry run plus this one) gave the same answers.
(a) and (b) hold for all four types. Every payload file's modTime was at or after the add's start cut to the second, and a changed re-add moved every file forward (5/5 for big png). modTime minus host start ranged from -0.49 s to +0.57 s, so the start second was never missed. The value stayed the same when listed again.
(c) Format is RFC3339 UTC with a fixed `.000Z` ending, e.g. `2026-11-30T22:17:14.000Z`: whole seconds, which looks like the write time cut down to the second. Go's time.RFC3339Nano parses it. (d) The value always fell in [floor(start), end] of the host clock.
An add of IDENTICAL bytes does not move modTime for any type. It returned 200 in 0.2-0.4 s against 0.8-1.7 s for a real add, so OpenViking seems to skip it. Because of this, storedSince returns false after an identical re-add that errors. This spike did not test whether such an add can error.
This settles the question for these four types. Limits: one small sample per type. Not tested: a revert to an older version's bytes, and adds that take minutes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl5/spike.sh`, which the command used
- `files/drive.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl5/drive.py`, which the command used
- `files/fake.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl5/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-cl5/mkconf.py`, which the command used
