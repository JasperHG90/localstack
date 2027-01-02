---
type: verdict
title: 'Verdict: hermes-heartbeat-trial reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-heartbeat-trial: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:32:37+00:00'
slug: hermes-heartbeat-trial
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The code, settings and tests are sound, and every gate and eval row is green. Three sentences of the new section in `.okf/components/hermes.md` are wrong or misleading against the plugin at the pinned commit. All three are plain text fixes, so none needs a second review.

## Checked

- **Gates.** I ran `gate_stamp hermes-heartbeat-trial`: green, fingerprint e9b2effb7c15. `pre_commit`, `cli_tests` and r1 to r13 all exit 0.
- **Pin.** I downloaded the archive of commit 2caa79e6 again. Its SHA-256 is 80a3f050..., as in `hermes.hcl`.
- **Rows r1 to r13.** I read each test against its `fails_when`. In a scratch copy I then broke five things: no removal of the old copy, no SHA-256 check, no `known_plugin_toolsets`, no `source_url`, and a copy into the profiles. Tests failed each time. The first four failed on the matching assertion; in the fifth the setup script itself failed when heartbeat2 was absent, so that run does not isolate r13's assertion.
- **Settings.** Names, types and defaults agree with the plugin's `plugin.yaml`. `allow_gateway_injection` is read from the plugin's entry and not from `settings` (`plugins_context.py`). The toolset is named `heartbeat2`, and `_enabled_plugin_toolsets` in Hermes does what the comment and the mail setting rely on.
- **Row r14, judged by reading.** Every item it asks for is on the page. I checked the sentences against `governor.py`, `policy.py`, `poller.py`, `commands.py`, `tool.py` and both spikes. These hold: `/pulse add`, `/pulse ok`, `/pulse status` (lists active, proposed and paused items), `/pulse cancel` (also on a proposal), limits per chat, `owner_asked` after confirmation, rewording without asking, the cap in dollars, and the data folder.
- **The difference from the plan's wording** is right: the cap exemption is `owner_class(w) and one_shot(w)`, so a repeating reminder can be skipped.
- **Turns from other agents** see the tool, and `creation_gate` refuses `a2a` with `non_gateway`. The result on the page is right, the reason is not (f2).

## Findings

- **f1** Quiet hours are not only for Hermes's own wakes. `gate` in `poller.py` applies `wake_quiet_until` to every wake, and `asked_in_quiet_hours` in `commands.py` exempts a one-time reminder of the operator only when it was asked for in the same quiet hours. The README says "Any other one-time reminder waits until they end." An operator who reads this page would expect a 23:00 reminder set at noon to arrive at 23:00. Say that the daily limits do not stop these reminders, and that quiet hours do hold one that was set earlier.
- **f2** `deliverable_platform` in `policy.py` accepts `desktop` and `tui` when Hermes has `_plugin_local_session`, and 1.1.2 has it in `gateway/run_plugin_injection.py`. The operator uses Hermes Desktop, and the limits count for each chat there too. Say that the plugin refuses to set a wake in a turn from another agent, or name Desktop and the TUI as well.
- **f3** `limit_notice` is added in `intake.py` only when `owner_turn` is true, and once a day for each reminder. Say "and Hermes says so when you next write".

## Notes

- After a revert, the plugin's code also stays in `/opt/data/plugins/heartbeat2`, since `setup.sh` removes no plugin it no longer knows. Hermes does not load it, because `plugins.enabled` no longer names it.
- When Hermes rewords the operator's reminder by itself, the plugin marks it `agent_edited`. It then counts as Hermes's own, so the daily limits can hold it.
- The operator's own reminders count toward the four turns and three messages, so they can use up Hermes's allowance (spike 1 shows 7/4 and 6/3).
