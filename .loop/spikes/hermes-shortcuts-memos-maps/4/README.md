---
type: spike
title: Spike hermes-shortcuts-memos-maps/4
description: 'Live record: do the six new tools answer through the installed MacTools.app, and does the older reading still work on real data?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:57:36+00:00'
slug: hermes-shortcuts-memos-maps
n: 4
outcome_written: true
---

# Spike hermes-shortcuts-memos-maps/4

Live record: do the six new tools answer through the installed MacTools.app, and does the older reading still work on real data?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/live13.sh; bash /tmp/claude-1000/s/239563633393/scratchpad/reads.sh
```

## Outcome

Row r13, on the installed app, on 2026-12-31. Which of the two exceptions applied: the operator has not put a shortcut in the folder Hermes, so that one did. Full Disk Access is given, so the other did not.

- An MCP client that started the app with `serve` got 33 tools, and Hermes's gateway registered the same server (37 with Hermes's own four for MCP).
- Maps found the landmark, and gave time and both matched places for car, walk, cycle and transit. `plane` was refused.
- `shortcuts_list` gave none, and `shortcuts_run` named the folder and the app. Hermes's running configuration has the `ask` rule, and `explain_tool_call` of Hermes 1.1.2, run on that configuration, answers `ask` for `mcp__mac__shortcuts_run` and `allow` for two other `mac` tools. The question itself was not seen in Telegram, because there is no shortcut to run.
- Voice Memos was opened on the Mac for the first time. `voice_memos_search` read Apple's own database, so the columns are right there, and it holds no recordings. So `voice_memos_read` answered "no recording has this id": no real recording was read. Its speech to text was tried on the Mac with an invented recording of 70 numbered sentences in four parts, which followed on without a gap.

Full Disk Access also let the older tools meet real data. Three faults came out, all fixed in this ticket:
- One note whose text is not gzip broke every `notes_search` that got to it.
- `open -a Signal` does not find the app on this Mac, although it is in /Applications. The tool still said Signal was starting. It now opens the path, and says so when that fails.
- After Hermes's start at 00:44 UTC Nomad registered it on an IPv6 address, where Hermes does not listen, and the deployment failed its health checks. `preferred_address_family = "ipv4"` fixed it, and the next deployment was healthy.

Calendar, reminders, contacts, mail, notes and messages answer. WhatsApp, Signal and Telegram name the step the operator still has to take. The newest mail on the Mac is from September 2026, which the tool only reports.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/live13.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/live13.sh`, which the command used
- `files/reads.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/reads.sh`, which the command used
