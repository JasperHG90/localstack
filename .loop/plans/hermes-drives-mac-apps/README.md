---
type: plan
title: 'Plan: hermes-drives-mac-apps'
description: "Hermes operates desktop apps such as Outlook and Firefox on its MacBook."
slug: hermes-drives-mac-apps
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: [hermes-apple-tools]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T12:29:29+00:00'
---

# hermes-drives-mac-apps

Relayed from: none

## Intent

The operator also wants Hermes to use Outlook, Firefox "and so on" on the MacBook. These have no
narrow interface like Calendar has, so Hermes would look at the screen and click and type.

That needs the Screen Recording and Accessibility permissions, which let the model do anything the
logged-in user can, sending mail included. It goes around the limits of `hermes-apple-tools`. A
logged-in Firefox also puts web pages, which can carry instructions for the model, next to the
operator's accounts. ADR 0066 keeps the browser in the sandbox for that reason.

The operator has to choose first: which apps, a macOS user of its own for them or not, and whether a
person confirms each action. Outlook may not need the screen when its account is also in Mail.app and
Calendar.

It works when Hermes does one agreed task in one agreed app, and cannot use an app outside the list.

Done on 2026-12-30 and no longer part of this: Contacts, Finder, WhatsApp and Spotify
(`hermes-apple-tools`), Signal and Telegram (`hermes-reads-signal-and-telegram`), Microsoft 365 through
Mail and Calendar, stocks, weather and Office files in the sandbox, and web forms in the sandbox's browser.

What is left is Firefox and Chrome with the operator's logins, and other apps by screen control. That is the
riskiest part, for the reason above. A browser profile of its own, signed in only where Hermes should be,
limits it. The operator has to say whether they want it.

## Problems

- P1: Hermes cannot use apps that offer no interface for programs.

## Goals

- G1: Hermes operates the desktop apps the operator names, and no others.

## Outcomes

### O1: Hermes completes a task in a named desktop app
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`
- checked by: one task in an allowed app and one refused app
- seen by: operator

## Could invalidate this plan

- R1: macOS cannot limit screen control to named apps, so the list would be advice to the model only.
