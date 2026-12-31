---
type: spike
title: Spike shortcuts-take-text/2
description: 'Live record: does the changed shortcuts_run on the Mac run Say on the Mac with text and return that text?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:13:32+00:00'
slug: shortcuts-take-text
n: 2
outcome_written: true
---

# Spike shortcuts-take-text/2

Live record: does the changed shortcuts_run on the Mac run Say on the Mac with text and return that text?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/tool-live.sh
```

## Outcome

It holds, and it is the live record for eval row r3. The installed app was built from this ticket's `server.py` on top of `mac-tools-window`. A client of its own called `shortcuts_run` over MCP, as Hermes does, with two invented texts, one with accents, an emoji and a line break. Both runs ended without an error and gave the text back unchanged.

Hermes itself still ran the copy of MacTools that it started at 11:15, before the install. It takes the new one after `/reload mcp now` in its chat, or a restart.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tool-live.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/tool-live.sh`, which the command used
