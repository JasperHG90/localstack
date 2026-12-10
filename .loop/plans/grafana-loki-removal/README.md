---
type: plan
title: 'Plan: grafana-loki-removal'
description: After dashboards, alerts and logs run in OpenObserve and a soak shows nothing missing, remove Grafana and Loki and record the decision.
slug: grafana-loki-removal
status: draft
epic: grafana-to-openobserve
depends_on: [openobserve-logs, openobserve-service-dashboards, openobserve-log-dashboards, openobserve-alerts, openobserve-watcher]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:31:01+00:00'
---

# grafana-loki-removal

Relayed from: none

## Intent

The operator decided on 2026-12-09 to move everything off Grafana to
OpenObserve and retire Grafana and Loki. `openobserve-logs`,
`openobserve-service-dashboards` and `openobserve-alerts` build the
replacements while Grafana and Loki keep running. This stub holds the end:
a soak, then the removal. The operator promotes it once the soak has run.

**Soak gate.** For 7 consecutive days: every OpenObserve alert that has a
Grafana twin fired whenever its twin fired (or neither fired), the daily log
line count in OpenObserve is within 1% of Loki's per source, and every
OpenObserve dashboard panel that has a Grafana twin returned data. The
builder records each day's counts in the verdict.

**Removal.** `nomad_job.grafana` and `deployments/infrastructure/services/grafana.hcl`
with its `grafana/` folder (dashboards, `alert-rules.yaml`), the
`grafana_data` host volume, Grafana's Vault paths (except the Telegram bot token at
`default/grafana/telegram`, which `openobserve-alerts` reads: move it to a
neutral path first), OIDC client and edge route;
`nomad_job.loki` and `deployments/applications/services/loki.hcl`, the
`loki_data` host volume, the `loki` bucket and its credential, Alloy's Loki
writers, the Prometheus scrape targets for both, their firewall rules, the
tests, docs and `.okf` pages that name them, the C4 diagram, and a draft
decision record. If `tempo-removal` has not run yet, its Grafana pieces go
here and that stub drops them. Prometheus stays until
`prometheus-to-victoriametrics` or its successor decides its fate.

The outcome that shows it worked: `terraform plan` in both roots shows no
Grafana or Loki resource, and `grep -ril 'grafana\|loki'` over
`deployments scripts cli docs .okf` finds only history.

## Problems

- P1: Grafana and Loki still run beside OpenObserve, doing work OpenObserve now does, with their own memory, volumes, bucket, routes and alerts

## Goals

- G1: OpenObserve is the only place to read logs, dashboards and alerts, reached only after both agreed for 7 days

## Outcomes

### O1: The soak gate passes: 7 days of matching alerts, log counts and panels
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/grafana.hcl`
- checked by: daily counts recorded in the verdict meeting the gate for 7 consecutive days
- seen by: operator

### O2: Grafana, Loki and everything that exists only for them are removed
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/grafana.hcl`, `deployments/applications/services.tf`, `deployments/applications/services/loki.hcl`, `deployments/applications/storage.tf`, `deployments/applications/secrets.tf`, `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services/prometheus.hcl`
- checked by: `terraform plan` in both roots listing only Grafana and Loki resources as destroyed, the CLI suite, `just pre_commit`, `kmctl check`, and the grep finding only history
- seen by: operator

## Could invalidate this plan

- none
