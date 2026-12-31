---
type: spike
title: Spike hermes-morning-brief/6
description: Can a pre_tool_call hook stop session_search in jobs, context_from on a Mac-reading job, and a brief whose record changed?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:59:04+00:00'
slug: hermes-morning-brief
n: 6
outcome_written: true
---

# Spike hermes-morning-brief/6

Can a pre_tool_call hook stop session_search in jobs, context_from on a Mac-reading job, and a brief whose record changed?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 57; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/guard_probe.py
```

## Outcome

A `pre_tool_call` hook can do all three, with tools called by name and through `tool_call`. (a) It refuses `session_search` in a scheduled run and leaves it working in a Telegram chat.
(b) It refuses create and update when `context_from` names a job with `mac`, as id, name, list, list written as text, or id with spaces, and refuses adding `mac` or `mcp-mac` to a job that another reads. Hermes itself refuses names, but accepts ids. The hook sees the arguments before Hermes repairs them, so it must call `coerce_tool_args` first.
(c) During the brief's run it can compare the frozen record with the stored one and read all other jobs. It refused the Mac tool when another job read the brief and when the record changed after the start, also when the change made the record look right again. The frozen record is only in private code (`gateway.session_cron`), so a Hermes update can break it. The hook must then refuse.
This settles risk 4 for `session_search` and `context_from`, for changes made with the cron tool. Large results are not covered here (spike 4). The dashboard, API, CLI and `/cron` pass no tool hook. Check (c) catches their changes at the next run, but not a job that reads the brief's already saved answer.
Limits: temporary home, stand-in model and Mac server, consent cards answered yes by the probe. The run went through Hermes's own `execute`, but the probe built the gateway object and the frozen record that `execute` reads. Desktop control (`computer_use`) was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guard_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/guard_probe.py`, which the command used
