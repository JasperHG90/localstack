---
type: spike
title: Spike hermes-morning-brief/4
description: 'Where does Hermes 1.1.2 copy the text of a scheduled job so that a job with a terminal can read it: memory, session search, context_from, Telegram mirror, sandbox files?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:50:41+00:00'
slug: hermes-morning-brief
n: 4
outcome_written: true
---

# Spike hermes-morning-brief/4

Where does Hermes 1.1.2 copy the text of a scheduled job so that a job with a terminal can read it: memory, session search, context_from, Telegram mirror, sandbox files?

The command exited 1:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && SECTION=copies PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/brief_probe.py
```

## Outcome

R4 is real, in three places.

- `session_search` in another scheduled job found the text of the brief's session. Of 10 enabled agent jobs on the Mac, 6 have both a terminal and `session_search`. No setting that hides one job's session was found.
- `context_from` in another job put the brief's answer into that job's prompt. Hermes does not refuse it.
- A `mac` result over 50,000 characters was written into the sandbox when another job had left a connection open. So were two of five results just under that size in one turn (99,998 characters). One result of 50,000 and four in one turn were not copied.

Not a leak: the lab's provider `openviking_tools` sent nothing of the turn, while the upstream provider did. The mirror into the Telegram session is off unless the job sets `attach_to_session: true`.

Limits: sandbox, OpenViking and session were stand-ins in a temporary home, with the live settings. `cron/output` is on the Mac, where the sandbox cannot read it, per the briefing.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_probe.py`, which the command used
