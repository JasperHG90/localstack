---
type: spike
title: Spike hermes-a2a-agentgateway/2
description: Does a second Hermes profile keep the main profile's saved memory, tools and conversations out of A2A tasks, and what memory does it cost?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T09:20:43+00:00'
slug: hermes-a2a-agentgateway
n: 2
outcome_written: true
---

# Spike hermes-a2a-agentgateway/2

Does a second Hermes profile keep the main profile's saved memory, tools and conversations out of A2A tasks, and what memory does it cost?

The command exited 0:

```
bash /tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/all.sh /tmp/claude-1000/s/178916295249/scratchpad/a2a/guest
```

## Outcome

The setup of spike 1, with a second Hermes profile, `guest`, named under `gateway.platforms.a2a.extra.agents` in the main config. The gateway rewrites the route's path to `/guest`. The words `PLANT-MEMORY`, `PLANT-USER` and `PLANT-SOUL` sit in the main profile's files, and the fake model reports which of them, and which tools, each turn held.

**Settled: yes.**

- A guest turn held none of the main profile's words. A main turn in the same process held all three, so the check can see them.
- A guest turn offered only the todo tool the list named. The main profile kept its own tools.
- The guest route also ties a conversation to its caller: a second caller who used the first one's conversation id got an empty conversation. In the main profile (spike 1) that caller got the whole one.
- No tenant name or path tried through the gateway reached the main profile.
- One Hermes process serves both profiles. Programs used about 30 MiB more after six guest turns (310 to 340 MiB).

**The trap:** a forwarded task takes its tools from the guest's `platform_toolsets.cli`, not `a2a`. With a list for `a2a` alone, the guest offered the terminal, file writes, cron jobs, delegation, `execute_code` and `browser_exec`.

Not covered: a real model, the guest's web or OpenViking tools, whether the main profile's skills or environment reach the guest, and reading another caller's task by id, which spike 1 showed is possible for someone who has the id.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/all.sh`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/all.sh`, which the command used
- `files/run.sh`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/run.sh`, which the command used
- `files/gateway.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/gateway.yaml`, which the command used
- `files/main.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/main.yaml`, which the command used
- `files/guest.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/guest.yaml`, which the command used
- `files/guest-trap.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/guest-trap.yaml`, which the command used
- `files/model.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/model.py`, which the command used
- `files/keys.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/keys.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/client.py`, which the command used
- `files/main_only.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/main_only.py`, which the command used
- `files/with_guest.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/with_guest.py`, which the command used
- `files/trap.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/guest/trap.py`, which the command used
