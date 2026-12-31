---
type: spike
title: Spike mac-tools-window/4
description: Without LSUIElement, does a normal open bring the window to the front while serve runs, and does serve stay without a Dock icon?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:36:44+00:00'
slug: mac-tools-window
n: 4
outcome_written: true
---

# Spike mac-tools-window/4

Without LSUIElement, does a normal open bring the window to the front while serve runs, and does serve stay without a Dock icon?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/coexist.sh
```

## Outcome

Yes to both. Without `LSUIElement` a normal open put the window in front, and the run fails if it does not. `serve` was not an app process at all, so it has no Dock icon. It answered with all four permissions before, during and after the window.

This settles R3 and the part of R1 about the front. The build must drop `LSUIElement` from `Info.plist`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/coexist.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/coexist.sh`, which the command used
- `files/Info.plist`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/window-spike/Info.plist`, which the command used
