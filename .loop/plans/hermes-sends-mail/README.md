---
type: plan
title: 'Plan: hermes-sends-mail'
description: "Hermes sends a mail from the operator's Mac after the operator reads all of it in Telegram and taps Send."
slug: hermes-sends-mail
schema_version: '2.0'
epic: hermes-macbook
depends_on: [shortcuts-take-text]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:48:41+00:00'
---

# hermes-sends-mail

Relayed from: none

## Intent

Hermes can leave a mail in Drafts, and the operator has to go to the Mac to send it. ADR 0081 forbids sending,
because a mail that Hermes reads can hold instructions for the model. On 2026-12-31 the operator asked for a
question before it sends, answered in Telegram.

Hermes gets a tool that asks. It posts a card in the operator's chat with every address, the subject and the
whole text, and the buttons `Send` and `Don't send`. A tap on `Send` sends exactly what the card showed. The model
cannot tap and never calls the tool that sends. An unanswered card ends after an hour.

The card is our plugin's own, because Hermes's own question does not fit. It cuts the arguments at 600
characters, masks phone numbers, and offers `Session` and `Always`. A plugin can give that question its own text, but
then `approvals.mode: off`, which this Hermes has, lets the call through without a question.

A mail that is too long for a few Telegram messages is refused, so that the operator can read all of it.
Attachments are not part of this. An ADR records the exception to ADR 0081.

## Problems

- P1: Hermes cannot send a mail that the operator wants sent.

## Goals

- G1: Hermes sends a mail when the operator has read all of it and said yes, and at no other time.

## Outcomes

### O1: A tap on Send sends exactly the mail on the card, once
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/server.py`, `deployments/applications/services/hermes/mac_tools_guard.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`
- checked by: tests of the card, the tap and the refusals, and one mail to the operator on the Mac
- seen by: operator

### O2: The pages and a decision record say when Hermes may send
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/let-hermes-use-your-mac-apps.md`, `.okf/components/hermes.md`, `.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`, `new:.okf/decisions/0084-hermes-sends-a-mail-after-the-operator-taps-send.md`
- checked by: review
- seen by: operator

## Could invalidate this plan

- R1: Someone other than the operator could tap the button, or the plugin could not send the card or the mail
  from outside a turn of the model. Hermes refuses a stranger's tap before the plugin sees it, and the plugin can
  run a tool outside a turn. The plugin also checks that the tap comes from the chat and the person who asked, and
  posts the card with Telegram's own API: spike:hermes-sends-mail/1.
- R2: The model could reach the sending tool by another way, such as `tool_call` or a cron job. A hook that blocks the
  tool stops both a direct call and one through `tool_call`, while the plugin can still run it. The existing guard
  already refuses cron jobs and every chat but the operator's: spike:hermes-sends-mail/1.
- R3: The model could send without a card when the plugin does not load, or when the server with the new tool arrives
  before the plugin. `approvals.tools` gets `deny` for the sending tool. That stops the model without any plugin, also
  through `tool_call`, while the plugin can still run the tool: spike:hermes-sends-mail/2. The configuration and the
  plugin go to the Mac before the server does.
