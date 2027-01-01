---
type: plan
title: 'Plan: hermes-guard-automatic-turns'
description: "The guard on the Mac's tools refuses a turn that Hermes started by itself in the operator's Telegram chat."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:42:39+00:00'
slug: hermes-guard-automatic-turns
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-guard-automatic-turns

Relayed from: none

## Intent

On 2027-01-01 the operator asked to fix `mac_tools_guard` for automatic turns. The guard keeps the Mac's tools (mail,
chats, calendar, shortcuts) for the operator. It asks only two things: is this a Telegram session, and is it no scheduled
job. Hermes can also start a turn in that chat by itself, and then both answers are the same as for a typed message. So
such a turn can read mail, search earlier sessions and change the job `morning-brief`. What started the turn can be text
from outside, such as the output of a program, and the turn has a terminal with internet.

After this ticket the guard counts a turn as the operator's only when a message from the operator started it. The outcome
that shows it: a typed message still reads the calendar, and a `/loop` tick in the same chat is refused.

What follows is read in the source of the Hermes that runs (1.1.2). A spike ran all starts below except a resumed turn and
a kanban card (spike:hermes-guard-automatic-turns/2).

These start a turn in the chat without a new message:

- a `/loop` tick, and a heartbeat of the session
- the next rounds of a `/goal`
- the end or the output of a background process
- the result of delegated work
- a restart that resumes an interrupted turn, and a session handed over from the command line
- a plugin that calls `inject_message`, as `heartbeat2` would; it is not installed
- a card of Hermes's kanban board; our Telegram chat does not have that toolset

The webhook routes that send to Telegram have `deliver_only: true`, and start no turn.

Hermes has a public call, `turn_origin()`, but it names only background processes, delegated work and the kanban board. For
`/loop`, `/goal`, a resumed turn and a plugin it gives the same answer as for a typed message. So it is not enough.

Hermes does keep the message that started the turn, in `_SESSION_TURN_EVENT` of `gateway.session_context`. It is private
code. Hermes sets `internal` on every start in the list, except on one older path for `/goal` and heartbeats, which sets
`inherit_channel_pin`. So the guard reads that message:

- It is the operator's turn when there is such a message and both marks are off. The checks on Telegram and on scheduled
  jobs stay.
- Anything else is refused: no message, a mark that is on, or a mark that is missing because an update moved it. A new kind
  of automatic turn without a message is then refused too.
- One test of this replaces `operator` in the guard, so it also covers `session_search` and changes to `morning-brief`.
- The guard reads the message only for a call it has to judge. After an update that moves it, other tools keep working, and
  the refusal says that Hermes did not say who started the turn.
- Delegated work that a typed message started keeps the operator's turn while it runs. An automatic turn in the same chat
  could send it text with `delegate_task` and the action `steer`, and so make it read mail. So the guard refuses that
  action in a Telegram turn that is not the operator's, also inside `tool_call`, in every spelling that Hermes accepts.
- The refusal tells the model to ask the operator for a new message in the chat.

`morning-brief` keeps working, because a scheduled job has its own check, which does not change.

What the operator will notice: a `/loop` they made, the later rounds of a `/goal`, the turn that reports delegated work, and
a request that a restart cut off can no longer use the Mac. A typed message after it can. A message that joins a running
automatic turn does not change that turn. The first round after a typed `/goal resume` is refused too, because Hermes
marks it like its own rounds, and the plan accepts that. Delegated work that a typed message started keeps the Mac's tools, as today.

Not in this ticket: what Hermes read on the Mac earlier stays in the chat's history, and an automatic turn can see that. ADR
0081 already accepts that Hermes could leak what it reads. A plugin runs inside Hermes and could fake the marks.

`hermes-market-plugins` and `hermes-sends-mail` change the same file. This ticket needs nothing from them, so it does not
wait. Whichever lands later merges the other's lines. `send_mail` has its own copy of the old check, but a mail goes out only
after the operator's tap.

No new decision record: ADR 0081 and 0090 already keep these tools for the operator, and tests hold the rule. Both get a
dated correction, because they say "chat" where it is now "turn".

## Problems

- P1: The guard treats a turn that Hermes starts by itself in the operator's Telegram chat as the operator typing.

## Goals

- G1: Only a message from the operator, or a scheduled job that ADR 0090 allows, makes Hermes use the Mac's tools.

## Outcomes

### O1: The guard refuses the operator's tools in a turn that no message of the operator started
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`, `cli/tests/test_mac_tools.py`
- checked by: tests of the hook with a typed message, each mark on, a mark missing and no message, for a Mac tool, `session_search`, a change of the brief, a `steer` of delegated work and `tool_call`, and the brief's existing tests; then on the live Hermes one typed question and one `/loop` tick, recorded without what they read
- seen by: operator

### O2: The pages say that an automatic turn cannot use the Mac
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/let-hermes-use-your-mac-apps.md`, `.okf/components/hermes.md`, `.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`, `.okf/decisions/0090-a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md`
- checked by: `kmctl check` and review
- seen by: operator

## Could invalidate this plan

- R1: The hook cannot tell an automatic turn from a typed one: the message does not reach it, or one of the starts above has
  both marks off. Settled: all 12 kinds of automatic turn that ran had a mark on (spike:hermes-guard-automatic-turns/2).
  A turn resumed after a restart did not start in the spike, so for that one the source has to do: it sets `internal`.
- R2: The guard refuses the operator: a real message has a mark on, or reaches the hook without its message. Settled: all 19
  kinds of typed turn passed, among them a photo, a voice note, `/queue`, `/steer` and `/retry`
  (spike:hermes-guard-automatic-turns/2).
