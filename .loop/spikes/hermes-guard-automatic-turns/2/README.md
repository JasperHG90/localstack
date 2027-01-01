---
type: spike
title: Spike hermes-guard-automatic-turns/2
description: In Hermes 1.1.2, can a pre_tool_call hook tell each kind of turn the operator types in Telegram from each kind Hermes starts by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:28:50+00:00'
slug: hermes-guard-automatic-turns
n: 2
outcome_written: true
---

# Spike hermes-guard-automatic-turns/2

In Hermes 1.1.2, can a pre_tool_call hook tell each kind of turn the operator types in Telegram from each kind Hermes starts by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up; exec unshare -U --map-user=1000 --map-group=1000 python3 -u /tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py /var/tmp/guard-spike.zyQACg/src /var/tmp/guard-spike.zyQACg/venv/bin/python'
```

## Outcome

The plan's rule (event present, `internal` and `inherit_channel_pin` both off) separated all 19 kinds of typed turn from all 12 kinds of automatic turn that ran. The event reached the hook every time. This settles R2. It settles R1 for every start that ran, but one start of R1 was not seen: a turn that Hermes resumes by itself after a restart.

- **Typed, both marks off:** plain text, photo with caption, voice note, skill command, `/retry`, a message while busy, `/queue` and `/steer` (busy, idle, left over, behind a `/loop` tick), the first round of a `/goal`, a message or `/queue` after a restart, the delegated child of a typed turn.
- **Automatic, `internal` on:** `/loop` tick, heartbeat, later `/goal` rounds, process notice, delegated result, command line handover, `inject_message` by key and by origin, the delegated child of a `/loop` tick, a `/steer` that joins a `/loop` tick.
- **`/goal resume`, counted in neither:** the operator types it, but its first round has `inherit_channel_pin` on, so the rule refuses it.
- **Resume after a restart, not run:** after SIGTERM in a typed turn, SIGTERM in a `/loop` tick and SIGKILL, no turn started in the 25 seconds without a message. The source gives such a turn `internal=True`. The next typed message carries Hermes's note about the cut-off turn and has both marks off.

`turn_origin()` named only process notices and delegated results. The fallback with `HERMES_SESSION_MESSAGE_ID` was wrong once: a `/steer` left over after a `/loop` tick has no id. `/goal resume` has an id.

Limits: Hermes 1.1.2's own gateway, queue and Telegram adapter on Linux, one private chat, a stand-in Bot API and model, no network, a local terminal instead of SSH. The heartbeat was saved with Hermes's own class, and the handover was requested through Hermes's own store call. Not run: kanban cards, `/restart` typed in the chat, and a heartbeat in a chat without any earlier message.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guard_turns.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py`, which the command used
