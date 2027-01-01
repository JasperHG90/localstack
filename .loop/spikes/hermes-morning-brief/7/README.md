---
type: spike
title: Spike hermes-morning-brief/7
description: Does one live run of morning-brief read the Mac's apps and send one message to the operator's Telegram only?
tags:
- spike
generated:
  by: process:loopctl/4.3.0
  at: '2027-01-01T11:59:38+00:00'
slug: hermes-morning-brief
n: 7
outcome_written: true
---

# Spike hermes-morning-brief/7

Does one live run of morning-brief read the Mac's apps and send one message to the operator's Telegram only?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'python3 -' < /home/vscode/.cache/hermes-live/spk/brief_live.py
```

## Outcome

Yes. On 2027-01-01 the job that `applications/hermes/morning_brief.py` made ran once on the Mac, started with `hermes cron run`, with this ticket's server, plugin and setting for link previews live (Hermes job version 63).

- The run ended without an error in about two minutes. Calendar, reminders, mail, two chat apps (Messages and Signal) and voice memos were allowed and answered. The plugin refused no call.
- One delivery, to the operator's Telegram, and none elsewhere.
- The message has 1749 characters, no link, four lines under mail, and no empty part. The part for replies was left out.
- The largest answer held 25,126 characters, and none was written to a file.

WhatsApp and Telegram were not available: nobody linked them on the Mac yet. Signal was not running at first and answered the second time. One `tool_describe` asked for too many names at once and was repeated.

Limits: the deployed plugin is this ticket's code merged with that of two unmerged tickets, `hermes-sends-mail` and `hermes-reads-aloud`. Whether the message is right and useful is the operator's to say. One run does not show the schedule.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_live.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_live.py`, which the command used
