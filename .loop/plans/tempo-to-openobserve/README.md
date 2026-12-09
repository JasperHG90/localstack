---
type: plan
title: 'Plan: tempo-to-openobserve'
description: Move every trace producer onto Alloy, rebuild Tempo's five OpenViking panels as an OpenObserve dashboard kept in git, point the log links at OpenObserve and alert on its ingestion, with Tempo still receiving.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T11:49:50+00:00'
slug: tempo-to-openobserve
epic: null
depends_on: [mlflow-to-openobserve, openobserve-alloy-traces, openobserve-enterprise]
priority: null
schema_version: '2.0'
---

# tempo-to-openobserve

Relayed from: none

## Intent

`mlflow-to-openobserve` leaves traces going to both Tempo and OpenObserve:
Alloy's `otelcol.processor.batch` fans out to both exporters in
`deployments/infrastructure/services/alloy.hcl`. This ticket is the cutover.
When it is done, every span reaches OpenObserve through the node-local Alloy,
and the trace views, links and alert that read Tempo read OpenObserve. Tempo
keeps receiving: the soak and Tempo's removal are the draft stub
`tempo-removal`, which depends on this ticket.

Revised 2026-12-09 at the operator's direction: trace views move into
OpenObserve's own dashboards, defined as JSON in git, instead of Grafana
panels through the Infinity datasource. That drops Infinity, Grafana's
OpenObserve login and the user it needed. Grafana keeps the logs, the metrics
and the alerts.

1. **One road in.** OpenViking is the only producer that skips Alloy: its
   `deployments/applications/services/openviking/ov.conf.json` exports
   straight to Tempo at `192.168.2.47:4317`, and
   `scripts/check_openviking_config.py` refuses any other endpoint
   (`TEMPO_OTLP`). OpenViking runs with `network_mode = "host"`, so it can use
   Alloy's loopback receiver at `127.0.0.1:4319` the way embark does
   (`deployments/applications/services.tf`, `otlp_endpoint`). The dash tile
   that tells users to export to `ubuntu:4317`
   (`deployments/applications/services/dash/tiles.json`) points them at Alloy
   too. Bifrost exports no spans today, so the producers are embark and
   OpenViking.
2. **Dashboards as files.** Tempo feeds five TraceQL-metrics panels in
   `deployments/infrastructure/services/grafana/openviking.json` (counts by
   `span.ov_retrieval.outcome` for the keyword and diversity passes, p95
   `ov_postgres.*` duration by name, average `keyword_hits` and
   `ov_postgres.rows`). They become one OpenObserve dashboard, "OpenViking
   traces", with five SQL panels on the traces stream, in
   `new:deployments/applications/openobserve/dashboards/openviking-traces.json`.
   Integer span attributes arrive as strings, so averages `CAST` them
   (spike:tempo-to-openobserve/1). A script,
   `new:scripts/openobserve_push_dashboards.sh`, pushes every JSON file in
   that folder through OpenObserve's dashboards API as root, over the same
   SSH tunnel `scripts/openobserve_mint_ingest_token.sh` uses. It creates a
   dashboard that is missing, replaces one whose stored panels differ from the
   file (PUT with the current `hash`), and leaves an identical one alone, so
   the file in git wins. A `terraform_data` beside the OpenObserve job in
   `deployments/applications/services.tf` runs it on every apply
   (`triggers_replace = timestamp()`, as `terraform_data.openobserve_alloy_token`
   does), because OpenObserve keeps dashboards in its own database: a wiped
   volume or an edit in the UI changes nothing Terraform can see. `openobserve-metrics-dashboards` reuses the folder and the
   script for metrics dashboards. The Grafana panels stay until
   `tempo-removal`, because Tempo still feeds them.
3. **Log links.** The two Loki derived fields in
   `deployments/infrastructure/services/grafana.hcl` link a `trace_id` into
   the Tempo datasource. They become plain URLs into OpenObserve's trace view
   at `https://openobserve.lab.orangecluster.nl`. No service writes a
   `trace_id` into its logs yet, so O3 is checked with a hand-built log line
   pushed to Loki carrying the id of a real OpenObserve trace.
4. **Alert on ingestion.** `TempoTracesDropped` watches a Tempo counter that
   has no OpenObserve twin, so it stays until `tempo-removal`. Its job (warn
   when trace views go quietly wrong) gains a Grafana alert on OpenObserve's
   own Prometheus metrics: trace ingestion has stopped, or OpenObserve reports
   ingestion errors. Prometheus scrapes OpenObserve's `/metrics` for it
   (`deployments/infrastructure/services/prometheus.hcl`), and alerts keep
   their one Telegram route in Grafana.

The outcome that shows it worked: with OpenViking redeployed, the five panels
of the "OpenViking traces" dashboard in OpenObserve show data from the last 24
hours, including OpenViking spans that now arrive through Alloy, and a second
apply with no change to the JSON leaves the dashboard as it was.

## Problems

- P1: OpenViking exports spans straight to Tempo at `192.168.2.47:4317`, and `scripts/check_openviking_config.py` refuses any other endpoint, so changing the trace store means editing a producer
- P2: The OpenViking trace panels, the log-to-trace links and the trace-drop alert read only Tempo, so OpenObserve holds the traces but nobody can see or alert on them there

## Goals

- G1: Every span in the cluster reaches the trace store through the node-local Alloy, so the store can change without touching a producer
- G2: The operator reads and alerts on traces in OpenObserve with nothing lost from what Tempo shows today, and the trace dashboard is a file in git

## Outcomes

### O1: OpenViking exports traces to Alloy on 127.0.0.1:4319 and the config check requires that
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openviking/ov.conf.json`, `scripts/check_openviking_config.py`, `cli/tests/test_check_openviking_config.py`, `deployments/applications/services/dash/tiles.json`
- checked by: `uv run --directory cli pytest cli/tests/test_check_openviking_config.py` with a case that refuses `192.168.2.47:4317`, and OpenViking spans still arriving in OpenObserve after the redeploy
- seen by: calling code

### O2: The five OpenViking trace panels exist as an OpenObserve dashboard pushed from git on every apply
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `new:deployments/applications/openobserve/dashboards/openviking-traces.json`, `new:scripts/openobserve_push_dashboards.sh`, `deployments/applications/services.tf`, `new:cli/tests/test_openobserve_dashboards.py`
- checked by: tests that the dashboard JSON holds the five panels with their SQL, that the push runs on every apply, and that the push script creates, replaces and leaves alone as the API answers; after apply, each panel returning data for the last 24 hours in OpenObserve, a second apply leaving one dashboard with an unchanged hash, and a panel edited in the UI restored by the next apply
- seen by: operator

### O3: A trace_id on a Loki log line links to that trace in OpenObserve
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/grafana.hcl`
- checked by: a hand-built log line pushed to Loki with the trace_id of a real OpenObserve trace, opened in Grafana Explore, whose link opens that trace in OpenObserve
- seen by: operator

### O4: Grafana alerts to Telegram when OpenObserve stops ingesting traces or reports ingestion errors
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/prometheus.hcl`, `deployments/infrastructure/services/grafana/alert-rules.yaml`
- checked by: the rule's query returning a series in Grafana's alert preview, and the rule firing to Telegram while Alloy's OpenObserve exporter is pointed at a closed port
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve v1.2.0's traces stream cannot express the five OpenViking panels in SQL. Settled by spike:tempo-to-openobserve/1: all five came back as SQL time series that matched; dotted attributes become underscored Utf8 columns, so averages need `CAST(... AS DOUBLE)`.
- R2: OpenObserve Enterprise v1.2.0 cannot hold those five panels as a dashboard pushed idempotently from a JSON file through its API (no stable key to find it by, or an update that duplicates instead of replacing). Then the dashboard cannot live in git and part 2 falls back to the Grafana Infinity design. Settled by spike:tempo-to-openobserve/4: a v8 dashboard with the five SQL panels was pushed three times from one file and stayed one dashboard in one folder. POST mints its own id, so the script finds the folder by its unique name and the dashboard by exact title, then PUTs with the current `hash` (500 without, 409 stale); the `viewer` role reads it and the ingest token gets 401.
