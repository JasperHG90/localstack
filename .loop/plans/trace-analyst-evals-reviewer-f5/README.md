---
type: plan
title: 'Plan: trace-analyst-evals-reviewer-f5'
description: Deferred hardening from trace-analyst-evals, reviewer finding f5 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:23:22+00:00'
slug: trace-analyst-evals-reviewer-f5
status: draft
epic: trace-analyst
depends_on: []
priority: null
schema_version: '2.0'
---

# trace-analyst-evals-reviewer-f5

Relayed from: trace-analyst-evals, reviewer finding f5 in review round 1

## Intent

copyItems checks only the gateway's pattern, while the report also uses secrets.Found. A generic sk- key, a private key without its END line and a cut JWT are each copied for good and then sent to a model. caller and made_by go into the item's metadata with no check. at applications/cluster-maintainer/internal/analyst/evals.go:360.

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
