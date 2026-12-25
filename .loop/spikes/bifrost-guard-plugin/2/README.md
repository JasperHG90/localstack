---
type: spike
title: Spike bifrost-guard-plugin/2
description: How often do the candidate patterns hit 214 real prompts and replies and this repository's own files? Counts only.
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T09:25:11+00:00'
slug: bifrost-guard-plugin
n: 2
outcome_written: true
---

# Spike bifrost-guard-plugin/2

How often do the candidate patterns hit 214 real prompts and replies and this repository's own files? Counts only.

The command exited 0:

```
python3 /tmp/claude-1000/s/970455183487/scratchpad/spike/scan.py
```

## Outcome

The 12 patterns hit nothing in 134 real user messages and 80 real replies (December 2026 sample, texts cut to 8000 characters). In 30 million characters of this repository's files they hit 7 times, always on text shaped like a key.

Ruled out as rules: email (1456 hits in the files, 5 in real messages), any nine digits as a BSN (1166), and cards by Luhn (51, of which 26 start with 1, as timestamps do). The all-countries IBAN pattern had one hit and it failed mod-97, so the Dutch form is used.

It does not settle how often real tool output holds a key. The sample has no tool output, and repository files are only a stand-in. Counts only were printed. The sample itself stays in the git-ignored `tmp/`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/scan.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/spike/scan.py`, which the command used
