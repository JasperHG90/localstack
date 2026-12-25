---
type: plan
title: 'Plan: prometheus-to-victoriametrics'
description: Replace Prometheus 3.2.1 on ubuntu with VictoriaMetrics single-node and keep Grafana for dashboards and alerts.
slug: prometheus-to-victoriametrics
status: draft
epic: null
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T11:49:48+00:00'
---

# prometheus-to-victoriametrics

Relayed from: none

## Intent

Swap the `prometheus` job (`docker.io/prom/prometheus:v3.2.1`, 1024 MB on
ubuntu, `deployments/infrastructure/services/prometheus.hcl`) for
VictoriaMetrics single-node. VictoriaMetrics reads the existing
`scrape_configs`, Consul discovery included, and answers PromQL, so Grafana
keeps its dashboards and its Telegram alerts with the `prometheus`
datasource pointed at the new job. Rewriting panels or alert rules is in
scope where MetricsQL differs.

It worked when every Grafana dashboard and every rule in
`deployments/infrastructure/services/grafana/alert-rules.yaml` reads from
VictoriaMetrics, the Prometheus job and its host volume are gone, and the
new job's measured memory is below Prometheus's.

Open when promoted:

- Keep Grafana alerting, or move the rules to vmalert and Alertmanager
  (native `telegram_configs`).
- Off-site copies: `vmbackup` snapshots to a SeaweedFS bucket, or none, as
  today.
- Whether Alloy pushes metrics (OTLP or remote write) instead of being
  scraped.
