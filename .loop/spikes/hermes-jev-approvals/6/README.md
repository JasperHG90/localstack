---
type: spike
title: Spike hermes-jev-approvals/6
description: With HERMES_YOLO_MODE gone and approvals.mode smart, do Hermes 1.1.2's scheduled jobs, webhooks, second profiles and background results still run risky commands at once, and can an A2A caller answer the question itself?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:12:16+00:00'
slug: hermes-jev-approvals
n: 6
outcome_written: true
---

# Spike hermes-jev-approvals/6

With HERMES_YOLO_MODE gone and approvals.mode smart, do Hermes 1.1.2's scheduled jobs, webhooks, second profiles and background results still run risky commands at once, and can an A2A caller answer the question itself?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python 3.12 python $D/jev-spike-hermes/drive/r4.py $V $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive'
```

## Outcome

Settles R4: with the plan's settings the risk does not hold. 23 of 23 checks held in the real gateway of Hermes 1.1.2 (commit d8778557), with `HERMES_YOLO_MODE` unset, the main profile on `smart`, `cron_mode` and `unattended_mode` on `approve`, and `triage` and `ship` on `mode: "off"` only.

- **Turns without a person ran at once**, without a question and without a request to the decision model: a scheduled job, a webhook run in the main profile, in `triage` and in `ship`, and the turns that Hermes starts when a background process or a background subagent ends. Each ran a recursive delete, an `execute_code` script and a push to `main`.
- **Control:** without the two settings, the main profile's webhook, job and background turns refused all three at once. `triage` and `ship` still ran them, because `mode: "off"` is enough there.
- **The gate was on:** in a Telegram chat, a command that the decision model approved ran without a question. One that it escalated brought up a question, and did not run after `/deny`.
- **A2A:** a command that the model approved ran. One that it escalated waited 300 s and was refused. The caller got a finished task with the chat model's own text. The question never reached Telegram.
- **The calling agent cannot answer it.** `/approve`, `approve` and `yes` from the same caller in the same context did nothing, and those three calls still had no answer 20 s after the refusal. Another caller in that context was rejected at once.

One correction to the plan: Hermes's defaults do not refuse every push. In an earlier run of this driver a push to another branch went through with the defaults, and only a push to `main` was refused.

Limits: Linux, with made-up Telegram, chat model, ssh and decision endpoint. The two profiles ran without the plugin `github_triage` and without their own tool lists. The gateway's time limit on A2A calls was not tried. A task with two refused commands would wait ten minutes, which is more than the 570 s of `A2A_REPLY_TIMEOUT`. That is arithmetic and was not run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r4.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/shim/ssh`, which the command used
