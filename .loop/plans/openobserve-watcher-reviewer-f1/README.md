---
type: plan
title: 'Plan: openobserve-watcher-reviewer-f1'
description: Deferred hardening from openobserve-watcher, reviewer finding f1 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:26:06+00:00'
slug: openobserve-watcher-reviewer-f1
status: draft
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-watcher-reviewer-f1

Relayed from: openobserve-watcher, reviewer finding f1 in review round 1

## Intent

If the write to STATE_FILE fails (volume not writable, disk full), check.sh prints the shell's error, then echoes its success line and exits 0. The state never moves, so the job re-sends the same down or back message every five minutes and Nomad shows the runs as successful. Checking the write and exiting non-zero would make the failure show in Nomad. at deployments/applications/services/openobserve-watcher/check.sh:51.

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
