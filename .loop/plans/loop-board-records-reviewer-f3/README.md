---
type: plan
title: 'Plan: loop-board-records-reviewer-f3'
description: Deferred hardening from loop-board-records, reviewer finding f3 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T08:14:27+00:00'
slug: loop-board-records-reviewer-f3
status: draft
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-records-reviewer-f3

Relayed from: loop-board-records, reviewer finding f3 in review round 1

## Intent

Record text is put in the body without escaping '<', so GitHub drops placeholders such as <model>, <url> and <owner> from the shown sentence on five real tickets, and an unclosed '<!--' in a later record could hide what follows it. at scripts/loop_board_sync.py:288.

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
