---
type: spike
title: Spike hermes-morning-brief/6
description: Can a pre_tool_call hook stop session_search in jobs, context_from on a Mac-reading job, and a brief whose record changed?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:58:01+00:00'
slug: hermes-morning-brief
n: 6
outcome_written: false
---

# Spike hermes-morning-brief/6

Can a pre_tool_call hook stop session_search in jobs, context_from on a Mac-reading job, and a brief whose record changed?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 57; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/guard_probe.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guard_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/guard_probe.py`, which the command used
