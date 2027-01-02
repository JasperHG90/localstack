---
type: spike
title: Spike hermes-hands-code-to-ship/1
description: Does a desktop chat of the main agent show as `desktop` to a plugin's guard, and does it share the gateway's github_triage database?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:43:14+00:00'
slug: hermes-hands-code-to-ship
n: 1
outcome_written: true
---

# Spike hermes-hands-code-to-ship/1

Does a desktop chat of the main agent show as `desktop` to a plugin's guard, and does it share the gateway's github_triage database?

The command exited 0:

```
ssh -o BatchMode=yes -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 'bash -s' < /tmp/claude-1000/s/133574640528/scratchpad/r1.sh
```

## Outcome

Settles R1, from the live install and its code; no test call was made from a desktop chat.

- Desktop chats of the main profile are stored with the source `desktop` (23 of them). `_set_session_context` binds that same value as HERMES_SESSION_SOURCE for each turn, with an empty platform and an empty cron mark. The guard can ask for: no platform, source `desktop`, no cron.
- The dashboard and the gateway both run with HERMES_HOME=/opt/data, and the plugin opens `$HERMES_HOME/github_triage.db`. So both use one database, and the gateway's look starts what a desktop chat queued.
- The dashboard passes no event of the turn, so a desktop chat cannot show whether the operator or Hermes started it. The plan accepts that.

To confirm after the deploy: one hand-over from the desktop app.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.sh`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/r1.sh`, which the command used
