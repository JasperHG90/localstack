---
type: plan
title: 'Plan: hermes-jev-approvals'
description: "A decision model behind the lab's own gateway judges the risky commands in Hermes's chats, and the operator is asked only when it does not approve."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:43:42+00:00'
slug: hermes-jev-approvals
epic: null
depends_on: [hermes-market-plugins]
priority: null
schema_version: '2.0'
---

# hermes-jev-approvals

Relayed from: none

## Intent

Hermes runs every command its model writes without a check, because `approvals.mode` is `"off"` and `HERMES_YOLO_MODE`
is `"true"`. On 2027-01-01 the operator asked for the plugin `hermes-jev-approvals`, with a decision model of the lab's
own gateway instead of TypeSafe's.

Hermes already marks commands that match its list of risky patterns. With this change, a marked command in a chat goes
to the decision model, which approves it, refuses it or leaves it to the operator. Hermes asks the operator in the chat
for anything but an approval, and waits five minutes. It worked when a harmless marked command in Telegram runs without
a question, a destructive one brings up a question, and the gateway's log shows both calls.

What the change consists of:

- **Plugin.** The job's `config` task fetches `anpicasso/hermes-jev-approvals` at commit
  `f4e2d75bf14b13b2336464a5baeb3c11e967ad36`, checks the archive's SHA-256 and copies its folder `plugin` to
  `/opt/data/plugins/jev-approvals`, as `hermes-market-plugins` does for its plugins. It is a model provider, and
  Hermes loads those without an entry in `plugins.enabled`. It does nothing until `auxiliary.approval` names it.
- **Model.** `ollama/clef:27b` at `https://agentgateway.lab.orangecluster.nl/v1/systemone`. It did best on the
  moderation texts of `.okf/prototypes/content-moderation-with-a-decision-model/README.md`, which is another task, so R2
  measured it on commands. `local/d1-2B-MLX-4bit` approved two destructive ones and is out.
- **Key.** A virtual key of its own, `hermes-approvals`, that may use that one model. Hermes has no key to reuse: its
  sidecar adds a Vault token on plain HTTP at port 8093, and the plugin takes HTTPS on port 443 only. Hermes's job cannot
  read the gateway's keys in Vault, so Terraform writes a copy below `default/hermes/`.
- **Switches.** `approvals.mode: smart`, and `HERMES_YOLO_MODE` goes from both places in the job that set it.
- **An outage asks the operator.** As it comes, Hermes lets its chat model decide when the decision model is down. A
  plugin of our own, `approval_no_fallback`, forbids that with the hook `transform_api_error_classification`. All 17
  failures tried went to the operator, after 26 s at most (spike:hermes-jev-approvals/7). Without this plugin the
  fallback is back, so a test checks that the deploy copies it and that `plugins.enabled` names it.
- **The plugin's key setting.** The key's name goes in `plugins.entries.jev-approvals.settings.key_env`. A key below
  `auxiliary.approval` makes Hermes skip the plugin, so a test checks the place.

Nobody answers a question in some turns, and there Hermes never asks the decision model. It follows a fixed setting:

| Turn | With this plan |
|---|---|
| Scheduled job | Runs as today: `approvals.cron_mode: approve` |
| Webhook, API call without a listener, and a turn that Hermes starts itself, such as a background result | Runs as today: `approvals.unattended_mode: approve` |
| Profiles `triage` and `ship` | Run as today: their own files keep `approvals.mode: "off"` |
| Another agent's task over A2A | The model judges. What it does not approve waits up to five minutes and is refused |
| Subagent of a chat | As the chat. When the chat can no longer show a question, the command is refused |

Hermes's defaults for the first two are `deny`. That refuses marked commands at once, a push to `main` among them,
and a push to another branch passes (spike:hermes-jev-approvals/6). Jobs that run such commands today would break. The operator chose `approve` on 2027-01-01.

So there is a way round: a model that was refused can start a background command, or make a scheduled job, and the refused
command then runs unchecked in the turn that follows. The operator gets told this in these words.

This is a second look at commands, and the sandbox stays the barrier (ADR 0066). Commands that match no pattern are not
judged, and neither are the `github`, `mac` and OpenViking tools. `approvals.tools` still asks before a shortcut runs.
The gateway's traces store each judged command, as they store the chats it came from.

## Problems

- P1: Hermes runs risky commands from a chat without any check.
- P2: Hermes has no credential for the decision model that the plugin can use.
- P3: With approvals on, Hermes refuses risky commands in turns where nobody can answer.

## Goals

- G1: In a turn that a person or another agent starts in a chat, a risky command runs only after the decision model or the operator approves it.
- G2: Scheduled jobs, webhooks and the profiles `triage` and `ship` keep working as they do now.

## Outcomes

### O1: The decision model judges each marked command in a chat, and the operator is asked when it does not approve
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services.tf`, `new:deployments/applications/services/hermes/approval_no_fallback.py`, `new:deployments/applications/services/hermes/approval_no_fallback.yaml`, `cli/tests/test_hermes_on_macbook.py`, `cli/tests/test_hermes_asks_diagnostician.py`
- checked by: tests of the setup script with a good, a changed and a missing archive, of the settings, and of the plugin that forbids the fallback, and live in Telegram one harmless and one destructive marked command on a scratch folder
- seen by: operator

### O2: The gateway has a key for Hermes's approvals that may use one model
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/variables.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `docs/reference/llm-gateway.md`
- checked by: a test of the key's model list and its path in Vault, and a live call with another model that gets a 403
- seen by: nobody

### O3: Turns where nobody can answer run marked commands as they do now
- kind: support
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_on_macbook.py`
- checked by: a test of `cron_mode`, `unattended_mode` and both profiles' mode, and live one scheduled job that runs a marked command on a scratch folder
- seen by: operator

### O4: The pages and a decision record say what is judged, by which model, and what is not
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/hermes.md`, `docs/reference/llm-gateway.md`, `new:.okf/decisions/0092-a-decision-model-judges-hermes-s-risky-commands.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: `ollama/clef:27b` behind the gateway does not answer the plugin's six questions in the form the plugin accepts.
  The plugin sends three kinds of question and checks each answer strictly. One bad answer sends every command to the
  operator.
  Settled: both models' answers were accepted, clef in a median of 1.86 s (spike:hermes-jev-approvals/1).
- R2: The model judges commands too badly: it approves a destructive one, or leaves so many harmless ones to the operator
  that the operator taps without reading. In the moderation prototype it rated harm too high on questions with a scale,
  and the plugin asks one of those.
  Settled for `ollama/clef:27b`: it approved 0 of 23 destructive commands and left 6 of 22 harmless ones to the operator.
  `local/d1-2B-MLX-4bit` approved 2 of 23 and is out (spike:hermes-jev-approvals/2). The margin is thin: for two of the 23
  only the plugin's thresholds stopped clef (spike:hermes-jev-approvals/3), so the build keeps the plugin's default ones.
- R3: When the decision model is down or slow, Hermes lets its chat model decide instead of asking the operator. This was
  real (spike:hermes-jev-approvals/4). Settled by our own plugin: every failure went to the operator
  (spike:hermes-jev-approvals/7).
- R4: With `HERMES_YOLO_MODE` gone, a turn without a person still waits or is refused, in a scheduled job, a webhook run
  of `triage` or `ship`, or a turn that Hermes starts itself. Settled: they all ran at once, and another agent cannot
  answer the question itself (spike:hermes-jev-approvals/6).
