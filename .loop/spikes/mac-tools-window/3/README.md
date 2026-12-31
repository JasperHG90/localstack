---
type: spike
title: Spike mac-tools-window/3
description: Does a normal open show the window in front while `MacTools serve` runs from the same app, and does serve keep answering?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:36:41+00:00'
slug: mac-tools-window
n: 3
outcome_written: true
---

# Spike mac-tools-window/3

Does a normal open show the window in front while `MacTools serve` runs from the same app, and does serve keep answering?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/coexist.sh
```

## Outcome

A normal open started a second process with the window while `serve` ran from the same app. `serve` kept answering with all four permissions, also after the window closed, and only the window's process ended.

The window did not come to the front: the front app was a dialog of Shortcuts. Two more opens by hand, with Shortcuts in front, left the window behind it as well. The app was marked `LSUIElement`, a background app. Spike 4 tries it without that mark.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/coexist.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/coexist.sh`, which the command used
