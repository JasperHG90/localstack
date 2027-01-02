---
type: plan
title: 'Plan: hermes-heartbeat-trial'
description: "Hermes gets the plugin heartbeat2 on trial, so it can come back to a chat by itself, only for what the operator confirmed and with a low daily limit."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T07:57:07+00:00'
slug: hermes-heartbeat-trial
epic: null
depends_on: [hermes-guard-automatic-turns, hermes-jev-approvals]
priority: null
schema_version: '2.0'
---

# hermes-heartbeat-trial

Relayed from: none

## Intent

Hermes only answers. A scheduled job can start by itself, but it runs in a session of its own and does not know what a
chat was about. On 2027-01-01 the operator asked to look into the plugin `heartbeat2`, and on 2027-01-02 to go on until
that was done. With it, a chat can have a follow-up: at a set time Hermes takes a turn in that same chat.

This is a trial with low limits. It worked when `/pulse add in 5m ...` in Telegram brings a message within about fifteen
minutes, a wake that Hermes proposes does nothing until the operator sends `/pulse ok`, and `/pulse status` shows the
limits below.

What the change consists of:

- **Plugin.** The job's `config` task fetches `electricsheephq/heartbeat2` at commit
  `2caa79e6e8e94736808183356e04c2b188f82a64` (version 0.8.1), checks the archive's SHA-256 and copies it to
  `/opt/data/plugins/heartbeat2`, as it does for the other plugins. When that fails, the last copy stays.
- **Turns.** `plugins.entries.heartbeat2.allow_gateway_injection: true`. Without it the plugin cannot start a turn.
- **Limits.** `agent_can_create: "ask_first"`, `own_time_hours: 0`, `max_model_wakes_per_day: 4`,
  `max_messages_per_day: 3`, `role_turns_per_day_max: 1`, `timezone: "Europe/Amsterdam"`. Quiet hours stay at the
  plugin's 22:00 to 08:00.
- **Watchers off.** `probe_commands: ""`, and every `source_` setting that watches a command, file, process, address,
  event or silence is `false`. The plugin would run those on the Mac itself, outside the sandbox.
- **Mail.** `known_plugin_toolsets.email: ["heartbeat2"]` keeps its tool from turns that a mail starts.

What the operator should know before merging, all measured on Hermes 1.1.2:

- A wake has the tools of its chat. `mac_tools_guard` refuses it the Mac's apps and the old chats, but it can read what
  is already in its own chat, mail text included, and it has the web and the sandbox.
- The caps do not stop the operator's own reminders. A wake that Hermes marks as asked for counts as one of those, once
  the operator confirms it.
- Hermes can reword a reminder that the operator made, without asking.
- The decision model judges a wake's risky commands as in a typed turn. The turn after a background command still runs
  them unchecked, which ADR 0092 accepts.
- The plugin's cap in dollars does nothing here, because Hermes knows no price for our models.

Removing it is a revert and a deploy. Its data is in `/opt/data/plugin-data/heartbeat2`.

## Problems

- P1: Hermes cannot come back to a chat by itself with what that chat was about.
- P2: With its own defaults the plugin lets Hermes arm wakes unasked, take 24 turns a day, and run watchers on the Mac.

## Goals

- G1: Hermes can follow up in a chat at a set time.
- G2: It does so only for what the operator made or confirmed, and takes at most four turns a day of its own.

## Outcomes

### O1: A wake in a Telegram chat starts a turn in that chat
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_asks_diagnostician.py`, `cli/tests/test_hermes_on_macbook.py`
- checked by: tests of the setup script with a good, a changed and a missing archive, a test of the settings, and live one `/pulse add`
- seen by: operator

### O2: The plugin runs with the trial's limits, and without watchers
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_on_macbook.py`
- checked by: a test of each setting
- seen by: operator

### O3: The page on Hermes says what the plugin may do, what it cannot prevent and how to remove it
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `.okf/components/hermes.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: `mac_tools_guard` does not recognise a wake as an automatic turn, so a wake reads mail or old chats while nobody
  watches.
  Settled: the guard refused mail and old chats to every kind of wake, to work a wake delegated and to the notice of its
  background command, while typed turns read the mail (spike:hermes-heartbeat-trial/2).
- R2: The limits do not hold: Hermes arms a wake without the operator, or takes more than four turns a day of its own.
  Settled: every wake of Hermes waited for `/pulse ok`, and its own stopped at four turns and three messages
  (spike:hermes-heartbeat-trial/1).
