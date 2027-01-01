---
type: spike
title: Spike hermes-runs-the-loop/3
description: With approvals.mode off and HERMES_YOLO_MODE, does Hermes 1.1.2 answer an MCP server's question (elicitation) itself, or does it ask the operator in Telegram, and what do cron, webhook, a2a and subagents get?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:11:19+00:00'
slug: hermes-runs-the-loop
n: 3
outcome_written: true
---

# Spike hermes-runs-the-loop/3

With approvals.mode off and HERMES_YOLO_MODE, does Hermes 1.1.2 answer an MCP server's question (elicitation) itself, or does it ask the operator in Telegram, and what do cron, webhook, a2a and subagents get?

The command exited 0:

```
/var/tmp/spike-r2.ScMJBi/venv/bin/python /tmp/claude-1000/s/133574640528/scratchpad/spike-r2/who_answers.py
```

## Outcome

The risk does not hold: Hermes never answered a question itself. This settles risk 2 for Hermes's side. The real 1.1.2 gateway ran with its real Telegram adapter and MCP client, on a stand-in Telegram server with a scripted model. Every check gave the same result with our `approvals` block and HERMES_YOLO_MODE=true as with both unset.

- **Telegram:** the question came as a message with the buttons `1`, `2` and `Other`, under the text "1. Yes" and "2. No". Yes approved. No, no answer, `skip` and any other typed message refused. A typed `yes` approved. A late Yes, and a Yes from a person who is not allowed in, did nothing. Both of loopctl's forms work: no field, and one yes-or-no field.
- **Nobody to ask:** a webhook run and a scheduled job got a refusal at once, and no message was sent.
- **Subagents:** a `delegate_task` child asks in the chat too, with `Allow Once` and `Deny`. That wait is `approvals.timeout` (300 seconds by default), not `agent.clarify_timeout`.
- **Plugins:** the loop plugin's `modify` put the chat's folder in `repository`, directly and through `tool_call`, next to `mac_tools_guard`, which still kept `mac` to the chat.
- **Toolsets:** `telegram` needs the entry `loopctl`. A2A, whose list names only `github`, could not find or run the tools. A list that names no configured MCP server gets all of them, so those lists must keep `github`.

Not tested: loopctl itself (a stub sent its two forms), the ssh connection, whether loopctl agrees to ask when sshd started it, a real phone, mail, and the profiles `triage` and `ship`. With `loopctl` in the A2A list, a peer's "yes" reached the open question and counted as no. Only that one wording was tried.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/who_answers.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/who_answers.py`, which the command used
- `files/rig.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/rig.py`, which the command used
- `files/asking_server.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/asking_server.py`, which the command used
