---
type: plan
title: 'Plan: cluster-maintainer-metrics'
description: The RISC-V board and the agents on it are scraped and alert when they are down, and the diagnostician can see when a node last started.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:53:30+00:00'
slug: cluster-maintainer-metrics
epic: cluster-maintainer
depends_on: []
priority: null
schema_version: '2.0'
---

# cluster-maintainer-metrics

Relayed from: none

## Intent

Nothing watches the board that runs the cluster maintainer, and the agents say nothing
about how often they fail. The diagnostician also said that `ubuntu` had not restarted
on 2026-12-26 when it had, because no boot time reaches OpenObserve.

The operator asked for three things on 2026-12-27:

- `node_exporter` on the board, from Ubuntu's package, which only Prometheus's node may
  reach. The board joins the scrape job `node`, so the alerts on a node that is down,
  busy or full cover it, and so does the Node Detail dashboard.
- `/metrics` on the orchestrator and the diagnostician: how many tasks, how many failed
  and how long they took, per caller. Prometheus reaches it through the forwarder on the
  board, which lets in one more address. A question still needs a token, and agentgateway
  still passes no such request. The maintainer program is off and has no port, so it is
  left out.
- `node_boot_time_seconds` in what Prometheus sends to OpenObserve, a panel that shows
  it, and a line in the diagnostician's instructions to look at it.

OpenObserve gets only metrics that a dashboard or an alert reads (ADR 0048), so each new
metric comes with a panel or an alert.

## Problems

- P1: Nobody is told when the board or an agent on it is down or failing.
- P2: The diagnostician cannot see that a node restarted.

## Goals

- G1: The operator hears about a dead board or agent, and gets right answers about restarts.

## Outcomes

### O1: The board has the same alerts and dashboard as a cluster node
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/playbooks/configure_cluster_maintainer.yml`, `deployments/infrastructure/services/prometheus/prometheus.yml`
- checked by: a test of the playbook and the scrape target, and the live series
- seen by: operator

### O2: Prometheus counts the tasks of the orchestrator and the diagnostician, and an alert fires when one is down
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/server/server.go`, `deployments/infrastructure/services/prometheus/prometheus.yml`, `deployments/applications/openobserve/alerts/cluster-health.json`, `new:deployments/applications/openobserve/dashboards/cluster-maintainer.json`
- checked by: a Go test of the counts, a test of the alert's query, and the live series
- seen by: operator

### O3: The diagnostician answers from the boot time when asked whether a node restarted
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/prometheus/prometheus.yml`, `deployments/applications/openobserve/dashboards/node-detail.json`, `applications/cluster-maintainer/internal/diagnostician/handler.go`
- checked by: a question about ubuntu, asked of the live agent
- seen by: operator

## Could invalidate this plan

- none
