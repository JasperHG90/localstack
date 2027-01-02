---
type: verdict
title: 'Verdict: hermes-heartbeat-trial reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-heartbeat-trial: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:46:00+00:00'
slug: hermes-heartbeat-trial
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings are fixed in `.okf/components/hermes.md`, and the sentence added on reworded reminders is right. Nothing is left open.

## Checked

- I read the whole section "Coming back to a chat by itself" in the worktree and compared the changed sentences with the plugin's source as read in round 1.
- The added sentence, "It then counts as Hermes's own": `tool.py` sets `agent_edited` when Hermes changes the operator's reminder unasked, and `is_owner` in `policy.py` is then false.
- `git status` lists the same five staged files as in round 1. I did not rerun the gates in this narrow round, and did not diff the two round trees.

## Findings

- **f1** resolved. "Quiet hours do hold them: one set at noon for 23:00 comes at 08:00" agrees with `gate` in `poller.py` and `asked_in_quiet_hours` in `commands.py`.
- **f2** resolved. "The plugin refuses to set a wake there" agrees with `creation_gate` in `policy.py`, which does not accept `a2a`.
- **f3** resolved. "Hermes says so when the operator next writes" agrees with `limit_notice` and its `owner_turn` condition in `intake.py`.
