---
type: plan
title: 'Plan: hermes-plan-buttons'
description: "The operator decides on Hermes's plan for an issue with buttons on Telegram, and Hermes's commits are linked to the GitHub App."
slug: hermes-plan-buttons
schema_version: '2.0'
depends_on: [hermes-ships-an-issue]
tags:
- plan
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T14:01:37+00:00'
---

# hermes-plan-buttons

Relayed from: none

## Intent

Hermes sends its plan for an issue to Telegram, and the operator has to type `/triage build ID`. The
operator asked for an approve and deny flow with buttons, as the tools for the Mac have. Under the
plan come three buttons: `Build it`, `Only post it` and `Drop it`. A tap does what the command does
now, through the same code, and the buttons go away when the decision is final. The commands stay, for
a tap that failed and for an older plan.

Hermes's plugin API delivers taps (`register_sdk_button`), and only from people whom the gateway lets
in. The plugin checks as well that the tap is the operator's, in their own chat, as it does for the
command. The draft's id is in the button, and the draft is in the plugin's store, so a button works
after a restart of Hermes.

A tap's answer on Telegram is short and disappears, so the result also comes as a message, with the
link. Long plans are more than one message: the buttons are under the last one, so the operator has
seen all of it.

The operator also saw that Hermes's commits are not the App's. In the sandbox git has the author
`Hermes <hermes@localhost>`, which GitHub links to nobody. It becomes `localstack-hermes[bot]` with
the App's noreply address. This is in the sandbox's image, so the image gets a new version.

Left out: buttons for the messages about pull requests, and any change to what a build may do.

## Problems

- P1: To decide on a plan the operator has to copy an id into a command.
- P2: GitHub links Hermes's commits to no account.

## Goals

- G1: The operator decides on a plan with one tap.
- G2: Hermes's commits show as the GitHub App's.

## Outcomes

### O1: Buttons under the plan decide on it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/github_triage.py`, `docs/how-to/hand-a-github-issue-to-hermes.md`, `.okf/components/hermes.md`, `cli/tests/test_hermes_github_triage.py`
- checked by: tests that send a plan, tap each button as the operator and as others, tap twice, and tap after a reload
- seen by: operator

### O2: Commits from the sandbox have the App as author
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `applications/hermes-runtime/start.sh`, `deployments/applications/services.tf`, `cli/tests/test_hermes_runtime.py`
- checked by: a test that runs the start script's git settings and commits with them
- seen by: operator

## Could invalidate this plan

- Hermes may not deliver a tap on a message that the plugin sent with Telegram's API itself, or may deliver it in a profile whose plugin has no store. Then the buttons do nothing. Settled by spike:hermes-plan-buttons/1: the real Hermes delivered such a tap, and every profile uses one store.
