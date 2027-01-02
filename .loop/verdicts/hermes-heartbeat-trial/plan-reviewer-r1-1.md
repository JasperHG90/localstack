---
type: verdict
title: 'Verdict: hermes-heartbeat-trial plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-heartbeat-trial: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:04:39+00:00'
slug: hermes-heartbeat-trial
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break the plan. Both listed risks are settled by spikes that ran the real gateway of Hermes 1.1.2 with the pinned plugin, and no default left on lets the plugin act unasked or run programs on the Mac.

## Checked

Read from the pinned source and the spikes' output; nothing was run in this review.

- **R1 (spike 2).** The output shows mail and old chats refused for one-time, recurring, role, file and command wakes, for a delegated child (mail) and for a background command's notice (mail). Typed turns read the mail. `guard()` in the repo refuses on the same turn marks.
- **R2 (spike 1).** All four wakes of the model were `proposed`, `owner_asked` included. One role and six recurring wakes gave four turns and three messages. `TRIAL` in `hb.py` has the plan's settings. The cap counts per chat.
- **Settings.** Every key the plan names is in `plugin.yaml` with the matching type. There are six `source_` keys (silence, process, file, url, command, events), and the plan turns off all six.
- **Other defaults.** Own-time spans default to two a day, but `open_span` refuses while `own_time_hours` is 0. `bridge` works only in an own-time wake. The silence check-in, voice bridge and notifier are off. Keep-warm needs `/pulse warm on`. The only subprocess calls are in `probes.py`, for watchers.
- **A2A, from the coordinator's measurement.** Another agent's task gets the tool `pulse`, and its chat type is `dm`, so `dm_only` does not stop it. It still cannot arm a wake: `creation_gate` refuses a platform outside `MESSAGING_PLATFORMS` with `non_gateway`, before `ask_first` is reached, and `a2a` is not in that list. `list` shows only its own session's wakes, and `mutation_gate` answers `wrong_session` for a wake of another chat. `wrap_inbound` frames the text, so a peer cannot send `/pulse ok` as a command. `api_server`, `cron` and `cli` are refused by name. This is from reading the code, not from a run.

## Findings

None.

## Notes

For the builder, not findings:

- The plan does not say that `heartbeat2` has to be added to `plugins.enabled`. Hermes does not load a user plugin of kind `standalone` without it. The spikes' configuration had it. Test for it.
- `allow_gateway_injection` is a key of the plugin's entry, and the limits go under its `settings`, as in `hb.py`.
- Do the live `/pulse add in 5m` between 08:00 and 22:00 Dutch time. In quiet hours a one-time reminder waits until 08:00.
- Adding `a2a: ["heartbeat2"]` to `known_plugin_toolsets` would take a tool away that can do nothing there. Optional.
