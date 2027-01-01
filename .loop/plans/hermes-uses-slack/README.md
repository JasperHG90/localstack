---
type: plan
title: 'Plan: hermes-uses-slack'
description: "Hermes reads the operator's Slack and posts in one channel that the operator chose."
slug: hermes-uses-slack
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: [hermes-uses-office]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:17:18+00:00'
---

# hermes-uses-slack

Relayed from: none

## Intent

The operator asked on 2026-12-31 to read Slack and to post in one channel, and chose the Slack app on the Mac over an
app in the workspace.

- Reading: MacTools reads what Slack shows or keeps on the Mac. A spike has to tell which of the two works.
- Posting: MacTools opens the one channel through Slack's own link, checks on the screen that it is that channel, and
  types the message there. The post carries the operator's name. The Mac has to be unlocked.
- The tools never take the sign-in token out of Slack's files to call Slack's servers.

MacTools's code allows posts to that one channel only. This is one more exception to ADR 0081, so it needs a decision
record. The channel's name and id never go into this repository.

Tried on 2026-12-31 with `cua-driver` 0.82.1, the driver that Hermes's own `computer_use` uses, outside of Hermes:

- It clicked in Calculator and typed in TextEdit in the background. The pointer and the front window did not move.
- It reads Slack's window as text, seen on the sign-in page.
- Its `bounded` mode takes a list of apps and tools. With only Calculator and reading allowed, it refused a click,
  TextEdit, the clipboard and the whole screen. So the limit to Slack can be the driver's.
- Not tried: a signed-in Slack, posting, the channel limit (the list knows apps, not channels), a screenshot (it failed),
  and a locked screen.

Hermes must not find the driver before its use is limited: scheduled jobs have the toolset `computer_use`, and
`approvals.mode: off` puts the driver in its unrestricted mode.

The operator still has to sign in to Slack on the Mac, name the channel, and say whether Hermes asks before each post.

## Problems

- P1: Hermes cannot use this app.

## Goals

- G1: Hermes uses it within the limits above.
