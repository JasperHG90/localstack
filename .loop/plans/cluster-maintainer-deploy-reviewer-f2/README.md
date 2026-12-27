---
type: plan
title: 'Plan: cluster-maintainer-deploy-reviewer-f2'
description: Deferred hardening from cluster-maintainer-deploy, reviewer finding f2 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T23:18:48+00:00'
slug: cluster-maintainer-deploy-reviewer-f2
status: draft
epic: cluster-maintainer
depends_on: []
priority: null
schema_version: '2.0'
---

# cluster-maintainer-deploy-reviewer-f2

Relayed from: cluster-maintainer-deploy, reviewer finding f2 in review round 1

## Intent

The programs are recreated only when the copy task changed in the same run. If a run copies a new callers file and then fails before or during the start, the next run sees nothing changed, and the programs keep the callers they loaded at start. at bootstrap/playbooks/configure_cluster_maintainer.yml:118.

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
