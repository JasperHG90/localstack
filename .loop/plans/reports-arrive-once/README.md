---
type: plan
title: 'Plan: reports-arrive-once'
description: "A report to Hermes whose answer gets lost is sent again without reaching the operator twice."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:29:40+00:00'
slug: reports-arrive-once
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# reports-arrive-once

Relayed from: alerts-trigger-diagnosis, found while merging: Hermes 1.1.2 ignores the id on our reports.

## Intent

The orchestrator and the diagnostician send reports to Hermes's webhook, and try again every
minute for an hour. A try without an answer may have arrived, so it is repeated with the same
`webhook-id`, and Hermes 0.23.4 answered such a repeat with `duplicate`.

Hermes 1.1.2 ignores that header for our signature. It takes the id from the signed text, the
timestamp and the body, and the timestamp is new on each try. So the operator gets the report
twice. The Standard Webhooks signature covers `webhook-id`, and Hermes uses that id
(spike:reports-arrive-once/1).

`applications/cluster-maintainer/internal/report/report.go` signs that way instead. Hermes now
forgets an id when a delivery fails, so one id serves all tries of a report. That also covers a
gateway that fails after Hermes delivered, which ADR 0075 accepted as a risk. Hermes's
configuration and the secrets stay as they are.

It works when a report whose answer is lost, or that a gateway error follows, reaches the operator
once, and a report that Telegram refused is still sent again.

One case stays: when the gateway gives up while Hermes is still trying, the repeat is answered
`duplicate`, and the report is lost if Telegram then refuses it. Going back to Hermes 0.23.4 on
radxa brings back an id that stays taken after a refusal, and Hermes's page says so.

The docs change with it: `.okf/components/hermes.md`, a dated correction in ADR 0075
(`.okf/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md`), and
`.okf/proposals/alerts-trigger-a-diagnosis.md`, which still says that the alert diagnosis is not
deployed. It was deployed on 2026-12-31 and proven by a real outage that day.

Left out: a report that is lost because its sender restarts.

## Problems

- P1: A report whose answer gets lost reaches the operator twice.
- P2: Hermes's page and the proposal on alerts describe a state that has passed.

## Goals

- G1: The operator gets each report once, and can trust what the pages say about it.

## Outcomes

### O1: Every try of a report carries one id that Hermes checks and remembers
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/report/report.go`, `applications/cluster-maintainer/cmd/fakes/world.go`, `applications/cluster-maintainer/local_test.py`
- checked by: Go tests with a Hermes that checks the signature over the id and forgets the id of a failed delivery, and the local test of one alert
- seen by: operator

### O2: The pages say how repeats work now, and that the alert diagnosis is deployed
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `.okf/components/hermes.md`, `.okf/proposals/alerts-trigger-a-diagnosis.md`, `.okf/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md`
- checked by: the reviewer, and kmctl check
- seen by: operator

## Could invalidate this plan

- Hermes 1.1.2 might refuse the other signature on the lab's routes, or still deliver a repeat twice. It does neither (spike:reports-arrive-once/1).
