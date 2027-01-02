---
type: plan
title: 'Plan: hermes-hands-code-to-ship'
description: "The main agent hands a coding task to the ship agent, after the operator taps Build it under its exact text."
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

The operator: "Main hermes session should also be able to delegate coding work to ship". Today a build starts only from
an issue that the operator labeled. This ticket lets the main agent write the task in the operator's Telegram chat.
It works when the operator asks there for a code change, taps `Build it` under the task, and gets the link of ship's
pull request.

1. The main agent calls a new tool, `hand_to_ship`, with a repository, a title and a text. The tool writes nothing to
   GitHub. It refuses a private repository at once, and a text with characters that do not show.
2. The plugin sends the operator the repository, the title and the whole text, and says that they become a public
   issue. Below it are the buttons `Build it` and `Drop it`.
3. On `Build it` the plugin opens an issue with exactly that title and text, and queues the build that `/triage build`
   queues, with the same words as the plan. The branch, the pull request with `Closes #N`, the follow-up and the
   messages to the operator then work as they do now.

**Why buttons, and not `approvals.tools: ask`.** That question cuts its arguments at 600 characters, masks what looks
like a secret, ends after five minutes and offers `Always` (ADR 0082). A task is longer, and ADR 0088 wants the operator
to approve the plan itself. The triage's buttons already send a whole text in plain form. Only the operator's tap
reaches the plugin (spike:hermes-sends-mail/1, spike:hermes-plan-buttons/1).

**Who may call it.** Only a turn that the operator's own message in their Telegram chat started. `mac_tools_guard` holds
that rule for other tools already and gets this name too. Mail, other agents, webhooks, jobs and Hermes Desktop are
refused, and the guards of the profiles `triage` and `ship` do not allow it.

**No triage starts.** The issue gets no label. The workflow and the webhook route react only to the label `Hermes`, set by
the operator.

**A second tap or a lost answer makes no second issue.** The plugin keeps the issue's number with the task. When GitHub
gave no answer, it first looks for an issue with the same title and text that Hermes opened since the task was made.

SOUL.md tells the main agent to hand a change to a public repository's code to ship, and not to commit it itself. It also
says to put everything in the text that ship needs, because ship knows nothing of the chat, and nothing private,
because the issue is public.

Left out: private repositories, and a way for the main agent to steer a build that runs. The operator comments on the
pull request for that.

## Problems

- P1: The main agent cannot give coding work to the ship agent, so the operator has to write and label an issue.

## Goals

- G1: The operator asks for a code change in the chat, approves one text, and gets ship's pull request.

## Outcomes

### O1: After the operator's tap, a task from the chat becomes an issue and ship's build of it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/hermes/github_triage.py`, `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `docs/how-to/hand-a-github-issue-to-hermes.md`, `cli/tests/test_hermes_github_triage.py`, `cli/tests/test_hermes_github_ship.py`
- checked by: tests that nothing reaches GitHub before the tap, that the issue and the run get exactly the shown text, that a second tap or a lost answer opens no second issue, and that a private repository is refused, and one live task
- seen by: operator

### O2: Only a turn that the operator's message in their Telegram chat started may call the tool
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`
- checked by: tests that the guard refuses it in mail, A2A, a webhook, a job and a turn that Hermes started, directly and through `tool_call`
- seen by: nobody

## Could invalidate this plan

- none
