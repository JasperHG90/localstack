---
type: spike
title: Spike hermes-morning-brief/5
description: Do the newspaper jobs still have a terminal and send their own PDF from the sandbox to Telegram?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:58:55+00:00'
slug: hermes-morning-brief
n: 5
outcome_written: true
---

# Spike hermes-morning-brief/5

Do the newspaper jobs still have a terminal and send their own PDF from the sandbox to Telegram?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/paper_probe.py
```

## Outcome

The route works today. `daily-brief-daily` and `weekly-brief-sunday` are enabled, have the terminal tool, and have no delivery error.
The logs hold 10 newspaper PDFs fetched from the sandbox. The newest 9 of 18 daily deliveries and the newest 1 of 3 weekly ones came with a fetch within 120 seconds. The older deliveries have no fetch in the logs. No attachment error is logged near any delivery.
This settles risk 2 as the plan now words it: the newspaper jobs keep sending the PDF themselves. It does not undo spike 2, so a job without a terminal still cannot be relied on to attach it.
Limits: the fetch line names no job, so fetch and delivery are matched by time. Hermes logs the text's delivery and attachment errors, and no line was found that confirms the document itself. The weekly job rests on one delivery.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/paper_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/paper_probe.py`, which the command used
