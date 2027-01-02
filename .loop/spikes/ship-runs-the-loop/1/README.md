---
type: spike
title: Spike ship-runs-the-loop/1
description: In a webhook run of Hermes 1.1.2's profile ship, does a delegate_task child stay under our guard, does its result return inside the run, when does on_session_end fire, and do the loop-harness plugin's gates run over the profile's ssh terminal?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:03:13+00:00'
slug: ship-runs-the-loop
n: 1
outcome_written: true
---

# Spike ship-runs-the-loop/1

In a webhook run of Hermes 1.1.2's profile ship, does a delegate_task child stay under our guard, does its result return inside the run, when does on_session_end fire, and do the loop-harness plugin's gates run over the profile's ssh terminal?

The command exited 0:

```
unshare -rnm sh -c 'ip link set lo up && cd / && /var/tmp/spike-ship-r1/venv/bin/python /var/tmp/spike-ship-r1/drive/drive.py /var/tmp/spike-ship-r1 /home/vscode/workspace'
```

## Outcome

Settles R1: the risk does not hold, and the review needs no webhook run of its own, if the ticket makes two changes. The profile `ship` sets `delegation.gateway_mode: "inline"`, and `ended` in `github_ship.py` ignores a child. Without either one the build breaks. The real gateway (commit d8778557) ran `ship_profile.yaml`, the route `github-ship` and our plugin, each with a few changes, next to the harness's Hermes plugin. 23 of 23 checks held, in three setups.

- **(a) Guard:** each tool call of the child reached `pre_tool_call` with the run's platform, user and chat, also through `tool_call`. The guard refused the child `delegate_grant` and `github_ship_done`.
- **(b) Result:** by default `delegate_task` returns "dispatched", and the result comes later as a message in the same chat but in a new session, which does not know the task. With `inline` the result is in the tool's answer, and the run goes on. A limit of 3 seconds in `timeouts.tools.sequential_call` did not cut off a review of over 4 seconds.
- **(c) `on_session_end`:** it fires at the end of the child's turn and again at the end of the parent's, both with the run's chat. By default the parent's comes first, closes the row, and the guard then refuses the child everything. With `inline` the child's comes first. Today's `ended` then closes the row, and the parent can no longer call `github_ship_done`.
- **(d) Child or parent:** `agent.delegation_context.is_delegated_child_context()` is true in both hooks for the child only. The child also has its own `session_id` and `task_id`, and `platform="subagent"` in `on_session_end`. With it the guard refused `review_verdict` to the parent and let the child's through. It tells a child, not a reviewer: the builder writes the child's task, so it could ask any child for a pass.
- **(e) Gates:** all ran in `ship`'s own sandbox over its ssh settings, for parent and child, and none on Hermes's machine. `git commit` was refused to both. The child could load `loop-harness:loop-reviewer`.

Limits: Linux, a scripted model, and stand-ins for ssh, GitHub, Telegram and loopctl. So real loopctl's answers were not tested here (spike:hermes-runs-the-loop/2 ran its checks over ssh). Not tried: a review of many minutes, several children at once, and a restart during a review. `is_delegated_child_context` is Hermes's own code and not its plugin interface, so an update can move it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive.py`: a copy of `/var/tmp/spike-ship-r1/drive/drive.py`, which the command used
- `files/fakes.py`: a copy of `/var/tmp/spike-ship-r1/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/var/tmp/spike-ship-r1/drive/shim/ssh`, which the command used
- `files/loopctl_standin.py`: a copy of `/var/tmp/spike-ship-r1/drive/loopctl_standin.py`, which the command used
- `files/__init__.py`: a copy of `/var/tmp/spike-ship-r1/drive/recorder/__init__.py`, which the command used
- `files/plugin.yaml`: a copy of `/var/tmp/spike-ship-r1/drive/recorder/plugin.yaml`, which the command used
