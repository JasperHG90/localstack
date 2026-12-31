---
type: verdict
title: 'Verdict: hermes-shortcuts-memos-maps plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-shortcuts-memos-maps: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T00:32:10+00:00'
slug: hermes-shortcuts-memos-maps
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. The ask rule does prompt in Telegram with approvals off, the timeouts of the question and the call do not collide, and the spikes settle R1 and most of R2. The plan needs a revision on three points: long recordings are not covered, "asks before each run" is not what the rule guarantees, and O1's touches miss the new record and SOUL.md.

## Checked

By reading the Hermes 1.1.2 source, the repository, and both spikes. I ran nothing on the Mac.

- **Ask rule under `mode: off`:** `_run_approval_gate` skips the off bypass when `require_human` is set, and `tool_policy._ask` sets it. A Telegram turn counts as a gateway context and registers a notifier, so the card is sent. No person, cron or an unattended platform means a block.
- **Tool name:** `mcp__mac__<tool>`, matched without regard to case, the same prefix `mac_tools_guard.py` uses. A call through `tool_call` is judged again under its real name in `tools/calls.py`.
- **Approval and call timeouts:** the question waits 300 seconds before the call is sent, so the MCP limit of 300 seconds starts after the answer. The wait is left out of the 960 second tool deadline.
- **Server threads:** the MCP library runs a plain function in a worker thread, so a long transcription does not block the server.
- **Whisper from the server:** `server.py` runs with the Python in Hermes's own folder, so it can find `bin/transcribe.py` without a change to the role.
- **R1:** the spike shows all four ways to travel, and the made-up address.
- **R2:** the spike shows that `shortcuts list` works in the login session, which is also Hermes's. A real run is left open, as the plan says.
- **R3:** closed without Full Disk Access. The plan bounds the damage to O2 and says so.
- **Problems, goals, kinds and needs:** they match the prose. Three independent behaviours in one server, and no need to split.

## Findings

**p1.** `tools/mcp/models.py` sets 300 seconds per call, and `mcp_servers.mac` sets no `timeout`. The only voice evidence is one short sentence in `hermes-on-macbook/1`. Whisper runs there on the processor alone (`-ng`, 8 threads, `base`). Voice Memos are often meetings or lectures. When Hermes gives up, the thread and whisper go on, so a second try starts a second whisper beside it. `transcribe.py` has no limit of its own. `MAX_TEXT` is 20,000 characters, so the text of an hour is cut as well. The answer decides the design: a higher `timeout` in `config.yaml` (which O2 does not touch now), a stated maximum length, or a kept transcript read in parts. A spike should answer: how long does `transcribe.py` take on this Mac for 10 and 60 minutes of speech, for example made with `say`, and how many characters come out? Then the plan should say what happens with a recording that is too long.

**p2.** `tool_policy._ask` does not pass `once_only`, so the card offers Session and Always. `_persist_choice` then keeps the grant for the same tool and arguments, and `is_approved` returns before anyone is asked. The arguments are the shortcut's name, so the grant also survives a later edit of that shortcut. The new record would state a guarantee that does not exist. Two ways out: say in the plan and the record that Session and Always are the operator's own waiver for that name, or make each run ask, for example with a guard hook that returns `approve` with a new `rule_key` for each call.

**p3.** The prose says a new record allows the exception, and project rules forbid rewriting an accepted one, so touches should name the new record with `new:`, as earlier plans do. ADR 0081 itself gets at most a dated line. `SOUL.md` lists the `mac` tools in its routing table and says "nothing you have sends mail or messages for them". The earlier plan for these tools listed that file.

## Notes

Not findings; for the builder.

- Hermes 1.1.2 is not on `main` yet: it is only on `origin/land/hermes-update-1-1`, and `main` still pins 0.23.4. Start this ticket's worktree after that merge. A deploy from the current `main` would undo the update.
- Killing the `shortcuts` command may not stop the shortcut, because a helper of macOS runs it. Until that is tried on a real one, the tool should say that it got no answer in time and that the shortcut may still finish.
- Keep the limit for a shortcut well below 300 seconds, so the tool's own reason reaches Hermes before the call times out.
