---
type: plan
title: 'Plan: ship-keeps-the-operators-comments'
description: "A run of ship that dies no longer loses the operator's comments, and ship can read its own pull request."
slug: ship-keeps-the-operators-comments
schema_version: '2.0'
epic: hermes-macbook
priority: 1
depends_on:
- hermes-hands-code-to-ship
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T19:29:23+00:00'
---

# ship-keeps-the-operators-comments

Relayed from: none

## Intent

On 2027-01-02 the operator wrote a review on pull request 283. The run for it got three answers of 503 from the model
gateway within 12 seconds, moved to the Gemini fallback, and died there: Gemini refuses a chat that another model began
(`missing a thought_signature`). The review counted as handled from the start of that run. The operator asked what had
happened, and the next run got only that question. Its GitHub tools refused to read the pull request, so it read the
review with `curl` from GitHub's public API. It works when a dead run costs the operator nothing but time.

- On an open pull request, the task of a run that ended without `github_ship_done` goes into the next run's task, before what is new. This holds
  for failed checks and conflicts too.
- The profile `ship` has no fallback model. Hermes then keeps trying ship's own model, with its own waits.
- The guard lets a run read its own pull request with `get_pull_request` and `get_pull_request_files`, and no other.
  Comments still come through the plugin, which passes on the operator's only (ADR 0088). The refusal says so. The tool
  for the status stays shut: it does not show GitHub Actions, so ship would read `pending` for ever. The plugin already
  passes on a failed check with its log.
- A chat that somebody opens in the profiles `ship` or `triage`, as from Hermes Desktop, gets a refusal that fits: this
  chat has no tools, and a comment on the pull request starts a run. Today it gets the text for a triage run.

- Every answer of ship on a pull request says what it did. In the run of 20:45 ship sent its full summary twice, in a
  `tool_call` whose list lacked the last `]`. The guard could not read it and answered that the run may only use its
  shell. Ship took that for a limit on length and posted one line. All 7 lists that ship sent as text by then lacked it.
  So the guard says that the list is not valid JSON, and to send the same call and text again as a real list. And
  `github_ship_done` refuses a text under 200 characters, such as the "merge done" of 03:01, and asks for what changed
  for each point, what ran, and what could not.

Left out: carrying the task of a run that died before it opened a pull request, because the operator then approves a
plan or asks for a task again, and that text is complete and can contradict the old one; starting a dead run again without a comment, and keeping the sandbox away from GitHub's public API.

## Problems

- P1: A comment of the operator is lost when the run that got it dies.
- P2: The fallback model cannot go on with ship's chat, so a short outage of the model gateway ends the run.
- P3: Ship's GitHub tools refuse its own pull request, and a chat in its profile gets a refusal meant for another agent.
- P4: Ship sometimes answers on a pull request with one line that does not say what it did.

## Goals

- G1: A run that dies loses no work that the operator asked for.
- G2: Ship's tools and refusals fit its task.
- G3: The operator can read on the pull request what each run did.

## Outcomes

### O1: The next run gets the task of a run that ended without an answer
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `.okf/components/hermes.md`
- checked by: a test with a comment, a run that dies, and a second comment
- seen by: operator

### O2: A short outage of the model gateway does not move ship to another model
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes/ship_profile.yaml`, `.okf/components/hermes.md`
- checked by: a test on the rendered profile
- seen by: operator

### O3: Ship reads its own pull request, and a refusal says what to do instead
- kind: behaviour
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/github_triage.py`, `.okf/components/hermes.md`
- checked by: tests on both guards, for this pull request, another one, and a desktop chat
- seen by: operator

### O4: Every answer of ship says what it changed, what it ran and what it could not
- kind: behaviour
- goal: G3
- fixes: P4
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `deployments/applications/services/hermes/github_triage.py`, `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`
- checked by: tests with a list that lacks its last bracket, and with a text of one line
- seen by: operator

## Could invalidate this plan

- R1: Without a fallback, Hermes ends the run at the first failures of its one model instead of waiting, so the same outage still kills it. Settled for short outages by spike:ship-keeps-the-operators-comments/1: a webhook run without a fallback went on after 15 seconds of 503 and finished, and with a fallback the same outage ended it. By the code an outage over about 5 minutes still ends the run, and then O1 keeps its task.
