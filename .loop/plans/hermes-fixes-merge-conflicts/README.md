---
type: plan
title: 'Plan: hermes-fixes-merge-conflicts'
description: Hermes sees that its pull request conflicts with the base branch, and merges that branch into it.
tags:
- plan
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T18:52:39+00:00'
slug: hermes-fixes-merge-conflicts
epic: null
depends_on: [hermes-ships-an-issue]
priority: null
schema_version: '2.0'
---

# hermes-fixes-merge-conflicts

Relayed from: none

## Intent

Hermes looks once a minute at each pull request it opened, and goes on when a check failed or the
operator wrote something. It does not see a merge conflict. Pull request 237 got one when main moved,
and GitHub runs no checks on a pull request with a conflict, so nothing told Hermes or the operator.

The look already reads the pull request from GitHub, and the answer has `mergeable`: true, false, or
null while GitHub works it out. A conflict becomes one more failed check, with the name of the base
branch in it. So it gets what a failed check has: one run for each commit, three tries in a row, then
a message on Telegram, and a fresh count after the operator's comment or after the conflict is gone.
On null the look does nothing, and the next one asks again.

The run's task says to merge the base branch into the pull request's branch, to keep what both sides
changed, and not to rebase. A merge needs no forced push, and the operator's comments on lines stay
in place.

Main can bring changed workflow files into the merge, and the App may not change those. GitHub takes
a workflow file that another branch already has with the same content. If it refuses anyway, the run
says so in its answer on the pull request.

While this was built, the operator also asked that Hermes shows that it saw a comment: "Now I'm
left to guess". Each new comment, line comment or review of the operator gets the reaction 👀 at the
next look, also while a run is busy. A run that is busy takes the comment up afterwards, as now. A
refused reaction is logged and stops nothing.

Left out: a branch that is only behind main without a conflict.

## Problems

- P1: A pull request of Hermes with a merge conflict waits until the operator notices it.
- P2: The operator cannot tell whether Hermes saw a comment until its run ends.

## Goals

- G1: The operator finds Hermes's pull requests ready to merge.
- G2: The operator knows within about a minute that Hermes saw a comment.

## Outcomes

### O1: Hermes starts a run that merges the base branch when its pull request has a conflict
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/github_ship.py`, `docs/how-to/hand-a-github-issue-to-hermes.md`, `.okf/components/hermes.md`, `cli/tests/test_hermes_github_triage.py`, `cli/tests/test_hermes_github_ship.py`
- checked by: tests with a made-up GitHub that answers true, false and null for `mergeable`
- seen by: operator

### O2: The operator's comments on Hermes's pull request get the reaction 👀 when Hermes sees them
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes/github_triage.py`, `deployments/applications/services/hermes/github_ship.py`, `docs/how-to/hand-a-github-issue-to-hermes.md`, `.okf/components/hermes.md`, `cli/tests/test_hermes_github_triage.py`, `cli/tests/test_hermes_github_ship.py`
- checked by: tests that write as the operator and as others, in and out of a run
- seen by: operator

## Could invalidate this plan

- none
