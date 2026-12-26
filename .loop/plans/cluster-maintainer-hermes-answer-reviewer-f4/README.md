---
type: plan
title: 'Plan: cluster-maintainer-hermes-answer-reviewer-f4'
description: Deferred hardening from cluster-maintainer-hermes-answer, reviewer finding f4 in review round 2.
tags:
- plan
- hardening
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-26T00:08:34+00:00'
slug: cluster-maintainer-hermes-answer-reviewer-f4
status: draft
epic: cluster-maintainer
depends_on: []
priority: null
schema_version: '2.0'
---

# cluster-maintainer-hermes-answer-reviewer-f4

Relayed from: cluster-maintainer-hermes-answer, reviewer finding f4 in review round 2

## Intent

A few rare encodings still hide a copy: a log line with an emoji that carries a variation selector (U+FE0F counts as a word), color codes logged as the text \e[31m, HTML entities, percent-encoding, letters with separate accents, and an answer with zero-width characters both inside and between words. at applications/cluster-maintainer/internal/diagnostician/hermes.go:134.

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
