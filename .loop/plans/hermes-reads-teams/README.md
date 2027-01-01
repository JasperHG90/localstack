---
type: plan
title: 'Plan: hermes-reads-teams'
description: "Hermes reads the operator's Teams chats and channels, and can never write there."
slug: hermes-reads-teams
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: [hermes-uses-office]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:17:15+00:00'
---

# hermes-reads-teams

Relayed from: none

## Intent

The operator asked for read-only access to Teams on the MacBook on 2026-12-31. Three ways:

- Microsoft Graph with the operator's own sign-in. Channels need the consent of the organization's administrator, and
  the organization can require it for chats too.
- Teams on the Mac, whose local copy MacTools would read, as it does for WhatsApp. Teams is not installed. No source
  describes the format on a Mac, so this needs a spike after the operator signs in.
- Hermes's own `computer_use` reads the window of Teams. It can also click and type, so the limit to reading has to be in
  the driver's list of allowed tools. That list worked in a trial (see `hermes-uses-slack`).

The operator still has to say which account it is, and whether its organization allows an assistant to read it.


## Problems

- P1: Hermes cannot use this app.

## Goals

- G1: Hermes uses it within the limits above.
