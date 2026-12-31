---
type: spike
title: Spike hermes-morning-brief/1
description: Does a Hermes 1.1.2 scheduled job limited to the toolset mac get only mac tools, and can a plugin hook tell which job runs?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:50:20+00:00'
slug: hermes-morning-brief
n: 1
outcome_written: true
---

# Spike hermes-morning-brief/1

Does a Hermes 1.1.2 scheduled job limited to the toolset mac get only mac tools, and can a plugin hook tell which job runs?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 "cd /opt/nomad/hermes/1.1.2/src && SECTION=tools PYTHONPATH=\$PWD PYTHONDONTWRITEBYTECODE=1 perl -e 'alarm 55; exec @ARGV' .venv/bin/python -" < /home/vscode/.cache/hermes-live/spk/brief_probe.py
```

## Outcome

Settles R1: a job with `enabled_toolsets: ["mac"]` gets only the tools of `mac`. Built with `_construct_cron_agent` and the live settings, it is offered `tool_search`, `tool_describe` and `tool_call`, and those reach only `mcp__mac__*`. `tool_call` refused all nine other names tried, among them `terminal`, `viking_write`, `session_search`, `cronjob_manage`, `skill_view` and a connector. The hook sees a bridged call under the tool's own name.

The session id does not name the job. The newest 200 live scheduled sessions all have an id that starts with `local-`, none with `cron_`. The hook has to use `ctx.current_cron_execution().job_id`, which gave the right job on a copied thread context and after the session id changed. So compression, which keeps the id in the code read, does not matter for it.

Limits: `mac` was a stand-in server with one tool, no model ran and no compression ran. MCP adds `list_resources`, `read_resource`, `list_prompts` and `get_prompt` by itself, so the plugin needs a list of allowed names. `CronExecution` holds the job's id, not its toolsets. From the code, the running agent keeps the toolsets it started with, so a stored record that changes during a run can differ from them.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_probe.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_probe.py`, which the command used
