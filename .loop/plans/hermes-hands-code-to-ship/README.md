---
type: plan
title: 'Plan: hermes-hands-code-to-ship'
description: "The operator has the main agent give ship a task or an issue of one of their repositories, and it lands as a pull request."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T18:57:55+00:00'
slug: hermes-hands-code-to-ship
epic: hermes-macbook
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-hands-code-to-ship

Relayed from: none

## Intent

The operator: "I ALSO want to be able to invoke the ship subagent directly from the main agent. I want to be able to point
it to one of my repos and have it work on an issue that I pass it from the telegram chat (or from the desktop app). Then it
works on it and opens up a PR. Not always: sometimes the main agent will write the code. But when I do delegate to ship, it
must land as a PR in a repository." And: "the existing process should keep working". An earlier version of this ticket
opened a GitHub issue after a tap, which they rejected. It works when one message in either chat ends in a pull request.

- The main agent gets the tool `hand_to_ship`, with a repository, a task, and the number of a GitHub issue if there is
  one. It puts the task in the queue that builds use today, and the gateway's next look, within a minute, starts the run.
  So it also works from the desktop app, whose chats run in another process than the gateway. There is no button, and the
  code posts the task nowhere.
- **With an issue**, the branch is `hermes/issue-N` and the pull request closes the issue, as today. Ship does not get the
  issue's text, because strangers can write there (ADR 0088). The main agent reads it and writes the task. When ship
  already works on that issue, the tool says so and changes nothing.
- **Without an issue**, the run gets a number of ours, below zero in the table, and the branch `hermes/task-N`. Its pull
  request closes nothing. All else is the same: failed checks, conflicts, comments, and the messages on Telegram.
- When a run ends without a pull request, the operator hears it on Telegram, as today, in words that fit both ways in.
- It takes the operator's own public repositories only. The push proxy refuses the others.
- **Who may call it:** a turn that the operator's own message in their Telegram chat started, as for `ask_analyst`, or a
  chat of the desktop app. Mail, other agents, scheduled jobs and the two profiles may not. In the desktop app, Hermes
  does not say whether a message or Hermes itself started a turn, so every turn of such a chat may. The worst outcome is
  a pull request that the operator closes.
- SOUL.md says when to use it: when the operator asks for ship. Otherwise the main agent writes code itself, as today. It
  puts nothing private in a task, because the pull request is public.
- A new draft decision record says that the operator's own request replaces the approval of a plan for these runs. ADR 0088
  requires that approval, and ADR 0085 that the issue comes from the signed event. Both stay for the label route.

The label, the triage and its buttons do not change. Left out: a chat with ship itself, private repositories, and
`ship-keeps-the-operators-comments`.

## Problems

- P1: The operator cannot give ship work from a chat with the main agent.

## Goals

- G1: One message to the main agent makes ship open a pull request.

## Outcomes

### O1: The main agent hands ship a task or an issue, and it lands as a pull request
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/github_triage.yaml`, `deployments/applications/services/hermes/mac_tools_guard.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `new:docs/how-to/give-ship-a-task.md`
- checked by: tests from the call of the tool to the pull request, with and without an issue, on who may call it, and the tests of the label route as they are
- seen by: operator

## Could invalidate this plan

- R1: A desktop chat does not show as one to the guard, or the plugin there has another database than the gateway. Settled by spike:hermes-hands-code-to-ship/1: it shows as the source `desktop`, and both processes use one database.
