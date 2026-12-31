---
type: spike
title: Spike hermes-morning-brief/3
description: Does telegram.extra.disable_link_previews in Hermes 1.1.2 turn previews off on every path a scheduled job's delivery can take?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:50:38+00:00'
slug: hermes-morning-brief
n: 3
outcome_written: true
---

# Spike hermes-morning-brief/3

Does telegram.extra.disable_link_previews in Hermes 1.1.2 turn previews off on every path a scheduled job's delivery can take?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && SECTION=previews PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/brief_probe.py
```

## Outcome

Settles R3 for previews: with `telegram.extra.disable_link_previews: true`, every text send of the live adapter and of the standalone sender had previews off. That held for a link, a table and a long text in several parts, with `rich_messages` off and on. Without the setting the same send had no such option, so today a link may get a preview.

A file's caption carries no preview option. Only the standalone sender makes one, for a short text with one file; the live path sends the text and the file apart. That Telegram shows no preview for a caption was not tested here.

Limits: a fake bot recorded the calls and nothing reached Telegram. The adapter reads the setting when it is made, so the gateway has to restart. The setting covers every Telegram message of Hermes. A link stays clickable, so a tap on one that holds private text would still send it out.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_probe.py`, which the command used
