---
type: spike
title: Spike hermes-browser-extension/1
description: 'Do Hermes Browser Extension 0.5.0 and its companion plugin work with Hermes 1.1.2: connect, attach a tab, tab_snapshot, and tab_click after Approve once; and does Chrome''s id for the unpacked extension follow from its folder''s path?'
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:18:46+00:00'
slug: hermes-browser-extension
n: 1
outcome_written: true
---

# Spike hermes-browser-extension/1

Do Hermes Browser Extension 0.5.0 and its companion plugin work with Hermes 1.1.2: connect, attach a tab, tab_snapshot, and tab_click after Approve once; and does Chrome's id for the unpacked extension follow from its folder's path?

The command exited 0:

```
uv run --no-project --python /tmp/claude-1000/s/423458436875/scratchpad/browser-spike/venv/bin/python python /tmp/claude-1000/s/423458436875/scratchpad/browser-spike/r1.py
```

## Outcome

Extension 0.5.0 (the pinned release archive) and the plugin of commit `a12b6f4` work with Hermes 1.1.2 (the `v1.1.2` tag). This settles risk 1, within the limits below.

- **Run:** in Chrome's own side panel a chat was answered, the local test page was attached, and `tab_snapshot` returned its text. `tab_click` left the page's counter at 0 until Approve once was pressed, then it went to 1.
- **An approval waits 28 seconds.** Without a press the page stayed unchanged and Hermes got `approval_timeout` after about 28 s. So the operator has to be looking at the panel.
- **The id follows from the folder's path.** The manifest has no `key`. The id is the first 16 bytes of the SHA-256 of the real path, written as letters a to p. The same path in a new profile gave the same id, a copy in another folder gave another id, and a symlink gave the id of its target.
- The model is offered only `tool_search`, `tool_describe` and `tool_call` here. The browser tools ran through `tool_call`.

Limits: Chrome for Testing 161 on Linux arm64, headless, with the folder loaded by a start option, not through "Load unpacked" on a Mac. A scripted stand-in chose the tools, not a real model. The address and key were written into the extension's storage, not typed in its form. Typing, a new address, selecting and screenshots were not run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/r1.py`, which the command used
- `files/panel.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/panel.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/harness.py`, which the command used
