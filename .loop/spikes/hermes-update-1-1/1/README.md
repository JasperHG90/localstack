---
type: spike
title: Spike hermes-update-1-1/1
description: Does Hermes 1.1.2 build on the Intel Mac, and do our plugins, memory provider, sandbox and config work in it on a copy of the data?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T23:12:38+00:00'
slug: hermes-update-1-1
n: 1
outcome_written: true
---

# Spike hermes-update-1-1/1

Does Hermes 1.1.2 build on the Intel Mac, and do our plugins, memory provider, sandbox and config work in it on a copy of the data?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/rec11.sh
```

## Outcome

Hermes v1.1.2 built on the Intel Mac in a folder of its own, and ran beside the live 0.23.4 on a clone of `/opt/data`, without Telegram, mail, webhook, A2A and cron jobs.

- R1 settled: Hermes, both web interfaces, whisper.cpp and the added packages (av 18.1.1, sqlcipher3, telethon) build and import. Only Node's pin had to move, to 26.15.1.
- R2 settled: the shell in the sandbox, the OpenViking tools and the guard of the `mac` tools work. In an earlier call a `deny` rule in `approvals.tools` blocked a tool while `approvals.mode` was off. The config migrated from 54 to 61 without an error.
- R3 holds: the session database goes from schema 33 to 35 at the first start. Whether 0.23.4 opens schema 35 was not tried, so going back means putting the copy back.

Found on the way: v1.1.2 closes the shared ssh connection with `-O exit -- TARGET`, and our wrapper `files/ssh` would pass on `--` without the target. Not covered: Telegram, mail, A2A, webhook, the dashboard's sign-in, cron jobs.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/rec11.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rec11.sh`, which the command used
- `files/try11.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/try11.sh`, which the command used
- `files/ask11.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/ask11.sh`, which the command used
