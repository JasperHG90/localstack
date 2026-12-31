---
type: spike
title: Spike hermes-morning-brief/2
description: Does Hermes 1.1.2 fetch a MEDIA file from the sandbox when the scheduled job that names it has no terminal?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:50:33+00:00'
slug: hermes-morning-brief
n: 2
outcome_written: true
---

# Spike hermes-morning-brief/2

Does Hermes 1.1.2 fetch a MEDIA file from the sandbox when the scheduled job that names it has no terminal?

The command exited 1:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && SECTION=pdf PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/brief_probe.py
```

## Outcome

R2 is real. With no sandbox connection open in the gateway, delivery dropped the `MEDIA:/opt/data/newspaper/...pdf` line: 0 of 1 files left. With a connection under the key `default`, which scheduled jobs share, the same line worked. An idle connection closes after 300 seconds, so the PDF would arrive only when another job had just used the terminal.

A PDF that is already on the Mac, in Hermes's `cache/documents`, passed with no connection. So the brief needs a host path, not the sandbox path.

Limits: the sandbox was a stand-in and nothing was sent. How the file gets to the Mac was not tried. A job's `script` runs on the Mac before its agent, in its own process, so it could fetch the PDF and print the host path: that comes from reading the code only.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_probe.py`, which the command used
