---
type: spike
title: Spike hermes-codes/3
description: In the running gateway, does each new chat tool work once, and does a command of eleven minutes end while other chats go idle?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:13:22+00:00'
slug: hermes-codes
n: 3
outcome_written: true
---

# Spike hermes-codes/3

In the running gateway, does each new chat tool work once, and does a command of eleven minutes end while other chats go idle?

The command exited 0:

```
WAIT=1 bash /tmp/claude-1000/s/239563633393/scratchpad/gwtools.sh
```

## Outcome

Run on the live job, applied from the worktree with the ssh wrapper and the fixed `git_push_proxy.py` (review round 1). A Terraform plan afterwards showed no difference with the worktree.

- **In the running gateway, through its API:** session_search, delegation, todo, vision and terminal each worked once. `text_to_speech` worked in a cron job of the same gateway, because the API leaves voice out.
- **Telegram:** Hermes's own rule (`_get_platform_tools`) on the live config gives a Telegram chat all five new toolsets. A chat sent on Telegram itself needs the operator.
- **Eleven minutes:** a command of 660 seconds ended in the foreground, while three other chats went idle and Hermes closed their environments. Before the wrapper the same command was cut off after 61 and 180 seconds.
- `head` and `fingerprint` in run.json are those of the primary checkout, where a spike runs. The code under test is what runs on the MacBook.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/gwtools.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/gwtools.sh`, which the command used
