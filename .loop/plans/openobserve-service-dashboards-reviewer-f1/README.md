---
type: plan
title: 'Plan: openobserve-service-dashboards-reviewer-f1'
description: Deferred hardening from openobserve-service-dashboards, reviewer finding f1 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:44:12+00:00'
slug: openobserve-service-dashboards-reviewer-f1
status: draft
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-service-dashboards-reviewer-f1

Relayed from: openobserve-service-dashboards, reviewer finding f1 in review round 1

## Intent

The push script's substitution ${body//"$placeholder"/$BIFROST_UNMONITORED_KEYS} leaves the replacement unquoted. On bash 5.2 patsub_replacement is on by default, so an & in the value is replaced by the placeholder text (tested: value 'a&b' becomes 'a__BIFROST_UNMONITORED_KEYS__b'). The infrastructure root's Terraform replace() inserts the value literally, so the two roots would disagree for such a value. Quote the expansion: ${body//"$placeholder"/"$BIFROST_UNMONITORED_KEYS"}. at scripts/openobserve_push_dashboards.sh:124.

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
