---
type: plan
title: 'Plan: alerts-trigger-diagnosis'
description: "A critical OpenObserve alert starts a diagnosis, and Hermes sends its cause and next step to Telegram without keeping them in its chat history."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T09:49:20+00:00'
slug: alerts-trigger-diagnosis
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# alerts-trigger-diagnosis

Relayed from: none

## Intent

An alert on Telegram says that something is down, and the operator then has to find out why.
The diagnostician could answer, but only runs when someone asks.

When a critical OpenObserve alert fires, the operator still gets the alert at once, and some
minutes later a likely cause with a next step, without asking. ADR 0077
(`new:.okf/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md`)
holds the choice and its rules, and
`new:.okf/proposals/alerts-trigger-a-diagnosis.md` the design. Both ship with this ticket.

Each alert whose description starts with `[critical]` gets a second destination: OpenObserve's
own gateway proxy on loopback, which adds its Vault token. agentgateway lets the caller
`openobserve` through to the diagnostician. The diagnostician answers at once, because a
diagnosis can take eight minutes. It waits two minutes for other alerts, puts them in one
question, and runs one alert diagnosis at a time. One alert starts at most one in four hours,
where one alert is its name together with its filled-in description: `NodeDown` for a second node
is another alert. A recovered alert starts none.

The diagnostician's code sends the result to a new webhook route of Hermes, which delivers to
Telegram and runs no model. The model gets no tool for it. The report passes the filter that
Hermes's own questions get, so copied log text and secrets are withheld. A diagnosis that fails
is reported in fixed words.

The route does not mirror into the chat's history. Hermes stores a mirrored text as a message of
the operator, and a log line can steer what the model writes. For the same reason the route has
a secret of its own: with the maintainer's, the diagnostician could sign for the route that does
mirror.

OpenObserve calls the destinations of an alert one after the other and waits over 900 seconds for
an answer (spike:alerts-trigger-diagnosis/3). So `telegram` stays first in each alert's list, and
a test holds that. OpenObserve does not call again after an error when Telegram got the alert, so
an alert that fires while the gateway or the board is down gets no diagnosis until it repeats. A
recovered alert calls both destinations too, and only `{alert_status}` in the text tells it apart.
The alert's name and time are not unique, so the request's `messageId` cannot rest on them
(spike:alerts-trigger-diagnosis/2). The way through the gateway proxy and agentgateway is not
spiked. The test alert after the deploy covers it.

Two traps from spike:alerts-trigger-diagnosis/1. When the variable that holds the route's secret
is unset, Hermes takes the literal text from git as the secret. When it is empty, Hermes's webhook
does not start, and the maintainer's reports stop too. So the job must not start Hermes without a
value. And Hermes turns a link in the text into one that can be clicked, so the diagnostician's
code takes links out of what the model wrote.

When a newer version may help, code adds a line that suggests updating one component, after it
finds the name in the maintainer's list. The operator starts it through Hermes, as today. The
diagnostician never contacts the maintainer.

The orchestrator's `Reporter` moves to a package that both programs may import, because
`applications/cluster-maintainer/programs_test.go` forbids the diagnostician to import the
orchestrator's.

It works when a test alert gives one alert and one diagnosis on Telegram, and Hermes's history
does not hold the diagnosis.

Left out: restarting jobs, which neither agent can do, and warning alerts.

## Problems

- P1: Nobody investigates a critical alert until the operator asks.
- P2: An update that may fix the cause is not named to the operator.

## Goals

- G1: The operator reads a likely cause and a next step soon after a critical alert, without asking.

## Outcomes

### O1: A critical alert that fires gives one diagnosis on Telegram, which Hermes does not remember
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/diagnostician/handler.go`, `new:applications/cluster-maintainer/internal/diagnostician/alerts.go`, `new:applications/cluster-maintainer/internal/diagnostician/alerts_test.go`, `applications/cluster-maintainer/internal/orchestrator/report.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/compose.yaml`, `applications/cluster-maintainer/compose.live.yaml`, `applications/cluster-maintainer/compose.board.yaml`, `applications/cluster-maintainer/justfile`, `applications/cluster-maintainer/images_test.py`, `applications/cluster-maintainer/local_test.py`, `applications/cluster-maintainer/cmd/fakes/world.go`, `new:applications/cluster-maintainer/internal/report/report.go`, `applications/cluster-maintainer/README.md`, `deployments/applications/openobserve/alerts/telegram.json`, `deployments/applications/openobserve/alerts/cluster-health.json`, `deployments/applications/openobserve/alerts/backups.json`, `deployments/applications/openobserve/alerts/retrieval-quality.json`, `scripts/openobserve_push_alerts.sh`, `deployments/applications/variables.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/agentgateway/gateway.yaml`, `bootstrap/playbooks/configure_cluster_maintainer.yml`, `cli/tests/test_openobserve_alerts.py`, `cli/tests/test_cluster_maintainer.py`, `docs/reference/llm-gateway.md`, `.okf/components/openobserve.md`, `.okf/components/hermes.md`, `new:.okf/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md`, `new:.okf/proposals/alerts-trigger-a-diagnosis.md`
- checked by: tests of the diagnostician against a made-up model and webhook, tests of the alert files and routes, and a test alert after the deploy
- seen by: operator

### O2: A report can end with a suggested update of one component that the maintainer watches
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/cluster-maintainer/internal/diagnostician/hermes.go`, `applications/cluster-maintainer/internal/components/components.go`
- checked by: a test that a known name gives the line and any other name gives none
- seen by: operator

## Could invalidate this plan

- R1: An OpenObserve alert cannot start the diagnosis: its destination refuses the loopback proxy, cannot send the `A2A-Version` header, or fills the template to a body that is not a valid `SendMessage` request for some critical alert. Settled by spike:alerts-trigger-diagnosis/2 and spike:alerts-trigger-diagnosis/3.
- R2: Hermes cannot serve a second webhook route with a secret of its own next to the first, or it writes a delivered text to the chat's history without `mirror_to_session`. Settled by spike:alerts-trigger-diagnosis/1.
