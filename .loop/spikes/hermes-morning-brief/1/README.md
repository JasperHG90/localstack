---
type: spike
title: Spike hermes-morning-brief/1
description: Does a Hermes 1.1.2 scheduled job limited to the toolset mac get only mac tools, and can a plugin hook tell which job runs?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:48:43+00:00'
slug: hermes-morning-brief
n: 1
outcome_written: false
---

# Spike hermes-morning-brief/1

Does a Hermes 1.1.2 scheduled job limited to the toolset mac get only mac tools, and can a plugin hook tell which job runs?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && SECTION=tools PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/brief_probe.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_probe.py`, which the command used
