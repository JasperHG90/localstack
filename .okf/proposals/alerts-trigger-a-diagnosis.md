---
type: proposal
title: "Alerts trigger a diagnosis"
description: "How a critical OpenObserve alert reaches the diagnostician, how Hermes delivers the result to Telegram, and what was tried first."
tags: [proposal]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T09:45:34Z
sources:
  - resource: "applications/cluster-maintainer/internal/diagnostician"
  - resource: "applications/cluster-maintainer/internal/server"
  - resource: "deployments/applications/openobserve/alerts"
related:
  - /decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md
---

# Alerts trigger a diagnosis

> Built on 2026-12-30 and deployed on 2026-12-31. [ADR
> 0077](/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md)
> holds the choice and its limits. How it works now is in the
> [README](../../applications/cluster-maintainer/README.md), [Hermes's
> page](/components/hermes.md) and [OpenObserve's](/components/openobserve.md).

When a critical alert fires, the operator gets the alert at once, and a likely
cause with a next step some minutes later.

## Path of one alert

1. OpenObserve sends the alert to Telegram, as today, and to a second
   destination: its own gateway proxy on `127.0.0.1:18080`, with the path
   `/a2a/cluster-diagnostician`. The proxy adds OpenObserve's Vault token.
2. agentgateway lets the caller `openobserve` through to the diagnostician.
3. The diagnostician answers at once that it took the alert. It waits two minutes
   for other alerts and puts them in one question.
4. It investigates, and takes the cause and the next step from the answer.
5. Its code signs the report and posts it to a new Hermes route through
   agentgateway. Hermes sends it to Telegram.

## Tried before building

1. An alert destination accepts a loopback address, sends the `A2A-Version`
   header, and gives a valid `SendMessage` body for all 18 critical alerts
   (spike:alerts-trigger-diagnosis/2).
2. OpenObserve calls the destinations in order and waits over 900 seconds, so
   Telegram stays first (spike:alerts-trigger-diagnosis/3).
3. Hermes loads a second route with a secret of its own, and delivers without
   writing to the history (spike:alerts-trigger-diagnosis/1).

The way through the real proxy and gateway was not tried before the deploy. On
2026-12-31 the MacBook went down for an update. Five alerts gave one diagnosis,
which reached Telegram once Hermes was back.

## Work

| Part | Change |
|---|---|
| Alerts | a second destination and template, and that destination on each `[critical]` alert. The push script takes a file per destination |
| Access | `openobserve` in `cluster_maintainer_a2a_callers`, for the diagnostician |
| Diagnostician | a queue for alerts, the limits below, and a sender for reports |
| Shared code | the orchestrator's `Reporter` signed and retried already. That part is now `internal/report`, for both programs |
| Hermes | a second webhook route, and its secret from Vault |
| agentgateway | that one exact path, for `POST` only |
| Board | the new secret, which the playbook copies |

## Limits

- Only the status `firing` starts a diagnosis.
- One alert starts at most one diagnosis in four hours. One alert is its name
  together with its filled-in description, so `NodeDown` for a second node is
  another alert. Most critical alerts repeat every 30 minutes.
- One alert diagnosis runs at a time. Alerts that arrive meanwhile form the next
  question.
- The four hours count from the alert's arrival, and a failed diagnosis counts too.
  They are kept in memory, so a restart forgets them.
- A diagnosis that fails is reported in fixed words, without the error's text.
- The two minutes and the four hours are first guesses. Check them against a month
  of alerts.

## Done when

- A test alert gives one alert and one diagnosis on Telegram, and the diagnosis is
  not in Hermes's history.
- Ten alerts within a minute give one diagnosis.
- A repeated alert within four hours and a recovered alert give none.
- A report signed with the diagnostician's secret is refused on the maintainer's
  route.
- A log line that is copied into the cause is withheld.
- A suggested update names a component that the maintainer watches, and starts
  nothing by itself.

## Left out

- Restarting jobs. Neither agent can do it. It needs a program and a decision of
  its own.
- Warning alerts. Add them when the diagnoses of critical ones have proved useful.
