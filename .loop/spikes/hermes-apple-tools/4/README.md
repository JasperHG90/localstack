---
type: spike
title: Spike hermes-apple-tools/4
description: 'After the review fixes: does the rebuilt app keep its identity, answer over MCP without hanging, and stay refused outside Telegram?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:17:25+00:00'
slug: hermes-apple-tools
n: 4
outcome_written: true
---

# Spike hermes-apple-tools/4

After the review fixes: does the rebuilt app keep its identity, answer over MCP without hanging, and stay refused outside Telegram?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/maclive.sh 2>&1 | grep -v 'server.py:[0-9]*$\|^                              '
```

## Outcome

The record for r16 after the review fixes; it replaces spike 3.

- **Updates keep the identity:** three builds by the playbook, three CDHashes, and each later one meets the requirement of the first. A run without a change built nothing.
- **The installed app over MCP** (HOME=/opt/data): 23 tools, and all 17 that read were called. Each ended in a result or in a text with the missing step, `mail_read` now too. The slowest was Spotify, whose AppleScript waits 60 seconds for a click. No server was left behind.
- **The gateway** connected to `mac`, and its API got the guard's refusal.
- **An update stops the server that Hermes has running** (0 processes at the end of this run). Checked apart from this run with Hermes's own MCP code: with the server killed, the next call starts a new one and answers in about a second, so Hermes needs no restart.
- **Not proven here:** real calendars, mail and chats, which need the operator's clicks.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/maclive.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/maclive.sh`, which the command used
- `files/maclive.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/maclive.py`, which the command used
