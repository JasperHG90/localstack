---
type: spike
title: Spike hermes-a2a-agentgateway/1
description: Can agentgateway 1.8.1 sign callers in with a Vault-style token, send Hermes 0.23.4 a separate token for each, pass A2A v1.0 through, and keep callers apart?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T09:10:52+00:00'
slug: hermes-a2a-agentgateway
n: 1
outcome_written: true
---

# Spike hermes-a2a-agentgateway/1

Can agentgateway 1.8.1 sign callers in with a Vault-style token, send Hermes 0.23.4 a separate token for each, pass A2A v1.0 through, and keep callers apart?

The command exited 0:

```
bash /tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/all.sh /tmp/claude-1000/s/178916295249/scratchpad/a2a/spike
```

## Outcome

Local run of agentgateway 1.8.1 in front of the `0.23.4-3` Hermes image, with a fake model and self-signed tokens shaped like Vault's. `gateway-open.yaml` only checks who calls; `gateway.yaml` adds a rule on the A2A method.

**Settled: yes, on both risks.**

- One A2A route sits beside the model API on the same port. It checks the token, refuses an ungranted caller (403) and a missing, expired, or wrong-audience token (401), and sends Hermes a different token for each caller through `backendAuth.credentials[].expression`. Hermes's audit log names the right caller.
- A2A v1.0 passes through: card, send and streaming. The card's `supportedInterfaces` address becomes the gateway's, with `https` when the proxy in front sends `X-Forwarded-Proto`. `A2A_PUBLIC_URL` must have no path: with `/a2a/hermes` in it, the card's path came out doubled. The card's older top-level `url` is not rewritten.

**What it also showed:**

- Separate tokens do not keep callers apart. Hermes keys a conversation on its id alone, and `ListTasks` returns every caller's tasks with their replies. A second caller listed the first one's tasks, read a reply and continued the conversation.
- The method rule in `gateway.yaml` closes the way to learn an id: `ListTasks`, its old name, a duplicated `method` key, `/metrics` and `/` are all refused. Ids are 64 random bits. A caller who gets another's id some other way can still use it.
- Hermes's saved `MEMORY.md` and `USER.md` are in the prompt of every A2A turn, even with the memory tools left out of `platform_toolsets.a2a`.
- With `["todo", "no_mcp"]` the turn offered only the todo tool. `no_mcp` keeps the MCP servers out, checked with Hermes's resolver against the lab's config.
- A task sent in the first seconds after Hermes starts returns `TASK_STATE_COMPLETED` with no reply.

Not covered: a real Vault token, HAProxy in front, a task that runs for minutes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/all.sh`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/all.sh`, which the command used
- `files/run.sh`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/run.sh`, which the command used
- `files/gateway.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/gateway.yaml`, which the command used
- `files/gateway-open.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/gateway-open.yaml`, which the command used
- `files/hermes.yaml`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/hermes.yaml`, which the command used
- `files/model.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/model.py`, which the command used
- `files/keys.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/keys.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/s/178916295249/scratchpad/a2a/spike/client.py`, which the command used
