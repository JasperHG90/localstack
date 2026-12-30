---
type: spike
title: Spike hermes-apple-tools/3
description: 'Do the Mac tools work live: an update by the playbook keeps the app''s identity, the installed app answers over MCP without hanging, and the gateway refuses them outside Telegram?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:51:56+00:00'
slug: hermes-apple-tools
n: 3
outcome_written: true
---

# Spike hermes-apple-tools/3

Do the Mac tools work live: an update by the playbook keeps the app's identity, the installed app answers over MCP without hanging, and the gateway refuses them outside Telegram?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/maclive.sh
```

## Outcome

Live on the MacBook, with the playbook and the job of this ticket applied (the record for r16).

- **Updates keep the identity.** The playbook built three different versions of the app (three CDHashes). Each later one meets the first one's designated requirement, which is what macOS ties a permission to. A run without a change built nothing (`changed=0`).
- **The installed app answers over MCP** with HOME=/opt/data: 23 tools. All 17 tools that read were called once. `permissions` works. The other 16 end in a text; nearly all name the step a person has to do, because nobody has opened MacTools yet. No server was left running after its client had gone.
- **The gateway** has `mac` connected (23 tools and Hermes's 4 helpers for resources and prompts). A request through its API to use `mcp__mac__calendars` ends in the guard's refusal.
- **Found on the way and fixed:** in a first run `files_list` never came back. macOS was asking on the screen about Documents, and opening a folder waits for that click. The stuck call also kept the server alive after its client had gone. The tools now try the folder in a child process for ten seconds first, and say what is missing.
- **Not proven here:** reading real calendars, mail or chats. That needs the operator's clicks on the Mac.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/maclive.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/maclive.sh`, which the command used
- `files/maclive.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/maclive.py`, which the command used
