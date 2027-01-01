---
type: plan
title: 'Plan: hermes-ships-an-issue-reviewer-f7'
description: Deferred hardening from hermes-ships-an-issue, reviewer finding f7 in review round 3.
tags:
- plan
- hardening
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T22:34:01+00:00'
slug: hermes-ships-an-issue-reviewer-f7
status: draft
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-ships-an-issue-reviewer-f7

Relayed from: hermes-ships-an-issue, reviewer finding f7 in review round 3

## Intent

messages.id can still be reused, so a thread with an old list can delete a newer message that got the same id and send the old text again. AUTOINCREMENT on the column rules it out. at deployments/applications/services/hermes/github_triage.py:70.

## Problems

<!-- One line per problem this ticket fixes: - P1: text. Every problem is
fixed by at least one outcome. -->

- P1: The problem this ticket fixes, in one line.

## Goals

<!-- One line per goal the fixes serve: - G1: text. Every goal is served by
at least one outcome. -->

- G1: What fixing it serves, in one line.

## Outcomes

<!-- One block per outcome: a heading ### O1: what changes, then exactly these
one-line bullets. kind: behaviour (stands alone), support (serves another
outcome) or follow-up. goal: a G id. fixes: a P id. needs: none, or the O ids
it needs first, comma-separated. touches: the paths, CLI verbs or keys it
changes, each in backticks, comma-separated (new: marks a file it creates,
private: a git-ignored file the operator supplies).
checked by: the test or check that shows it. seen by: operator, calling code
or nobody. loopctl plan lint writes these to .loop/plans/SLUG/facts.json. -->

### O1: What changes, in one line
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `loopctl verb`
- checked by: the test that shows it works
- seen by: operator

## Could invalidate this plan

- none
