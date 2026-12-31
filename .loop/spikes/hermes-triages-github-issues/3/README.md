---
type: spike
title: Spike hermes-triages-github-issues/3
description: In Hermes 1.1.2, can a plugin refuse tools by session in a webhook run, send a draft to Telegram outside the chat's history, and answer a Telegram command from code without a model?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:44:04+00:00'
slug: hermes-triages-github-issues
n: 3
outcome_written: true
---

# Spike hermes-triages-github-issues/3

In Hermes 1.1.2, can a plugin refuse tools by session in a webhook run, send a draft to Telegram outside the chat's history, and answer a Telegram command from code without a model?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up && uv run --no-project --python 3.12 python /tmp/claude-1000/s/726457985712/scratchpad/spike-r2/drive_r2.py /tmp/claude-1000/s/726457985712/scratchpad/spike-r2'
```

## Outcome

Settles R2: the risk does not hold. The real gateway of Hermes 1.1.2 (commit d8778557) ran with a plugin of ours, a made-up model and a made-up Telegram, without a network. 34 of 34 checks held.

- **Guard.** The hook sees the platform `webhook` and the route (`HERMES_SESSION_USER_ID` is `webhook:github-triage`). Its refusal stopped a direct call, two calls in one answer, and calls through `tool_call`, `execute_code` and a subagent. A guard that raises also stops the tool. **A cron job escapes it:** there the platform is empty, and `terminal` ran. So the guard must refuse `cronjob_manage`, and it does when it allows only named tools. `toolsets: [triage]` alone is not enough: the tool of another plugin toolset still ran when the guard allowed it.
- **Issue.** The `pre_gateway_dispatch` hook gets the signed event before the run, under the chat id that the guard sees later. So code, not the model, can fix the repository and the issue number.
- **Draft.** Sent through the Telegram adapter, or straight to the Bot API, it is in neither the chat's stored history nor the next model request. `send_message_tool` does copy it into the history, and `ctx.post_message` does not reach Telegram from a webhook run (this route delivers to `log`). The adapter renders Markdown, which hides link targets, and sends without a sound. It cut 9,610 characters into 3 messages and sent 60,010 as a file. The Bot API without a parse mode, cut at 4,096 by our code, gave exactly the draft.
- **Command.** The handler got its argument, the sender and the chat. No model ran, and the command and its reply are not in the history. A sender who is not allowed and an issue whose text is the command did not reach it. With `busy_policy="dispatch"` it also runs during a chat turn. A Telegram reply to a draft does put the draft's text in the history.

Limits: Linux, not the MacBook. The made-up Telegram accepts everything, so its refusals of bad Markdown and its rate limits were not tried. The cron job was started by hand from the run, not by its schedule. Not covered: MCP tools, a restart between draft and approval, and buttons.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r2.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/drive_r2.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/fakes.py`, which the command used
- `files/__init__.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/plugin/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r2/plugin/plugin.yaml`, which the command used
