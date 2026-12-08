---
type: plan
title: 'Plan: tempo-to-openobserve'
description: Move every trace producer onto Alloy and rebuild Tempo's Grafana panels, log links and alert on OpenObserve, with Tempo still receiving.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T11:49:50+00:00'
slug: tempo-to-openobserve
epic: null
depends_on: [mlflow-to-openobserve, openobserve-alloy-traces]
priority: null
schema_version: '2.0'
---

# tempo-to-openobserve

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

`mlflow-to-openobserve` leaves traces going to both Tempo and OpenObserve:
Alloy's `otelcol.processor.batch` fans out to both exporters in
`deployments/infrastructure/services/alloy.hcl`. This ticket is the cutover.
When it is done, every span reaches OpenObserve through the node-local Alloy,
and the Grafana panels, links and alert that read Tempo read OpenObserve.
Tempo keeps receiving: the soak and Tempo's removal are the draft stub
`tempo-removal`, which depends on this ticket.

1. **One road in.** OpenViking is the only producer that skips Alloy: its
   `deployments/applications/services/openviking/ov.conf.json` exports
   straight to Tempo at `192.168.2.47:4317`, and
   `scripts/check_openviking_config.py` refuses any other endpoint
   (`TEMPO_OTLP`). OpenViking runs with `network_mode = "host"`, so it can use
   Alloy's loopback receiver at `127.0.0.1:4319` the way embark does
   (`deployments/applications/services.tf`, `otlp_endpoint`). The dash tile
   that tells users to export to `ubuntu:4317`
   (`deployments/applications/services/dash/tiles.json`) points them at Alloy
   too. Bifrost exports no spans today (no OTLP setting in
   `deployments/applications/services/bifrost.hcl`), so the producers are
   embark and OpenViking.
2. **Same views, new store.** Tempo gives Grafana five TraceQL-metrics panels
   in `deployments/infrastructure/services/grafana/openviking.json` (counts by
   `span.ov_retrieval.outcome`, p95 `ov_postgres.*` duration by name, average
   `span.ov_retrieval.keyword_hits` and `span.ov_postgres.rows`), the
   trace_id links on the Loki datasource, and the `TempoTracesDropped` alert
   in `deployments/infrastructure/services/grafana/alert-rules.yaml`.
   **Choice: keep Grafana as the one pane.** The five panels become SQL
   queries against OpenObserve's traces stream through Grafana's signed
   Infinity datasource (`yesoreyeram-infinity-datasource` 3.7.1, the newest
   that admits Grafana 11.5.2), which POSTs the SQL to
   `/api/<org>/_search?type=traces` with its backend parser, so alert rules
   can query it too. It is installed and provisioned in
   `deployments/infrastructure/services/grafana.hcl`, with basic auth in
   `secureJsonData` and OpenObserve's address in `jsonData.allowedHosts`
   (spike:tempo-to-openobserve/3). OpenObserve's own Grafana plugin is out:
   it asks only for `type=logs` and has no backend, so it cannot read traces
   or carry an alert (spike:tempo-to-openobserve/2). Integer span attributes
   arrive as strings, so averages `CAST` them (spike:tempo-to-openobserve/1).
   Why: every dashboard and
   alert is a file in git that Grafana provisions read-only today, alerts
   reach Telegram through one Grafana contact point (`telegram-default`), and
   the operator reads traces next to the logs and metrics they explain.
   Native OpenObserve dashboards would split dashboards across two UIs, put
   them in a database that Terraform does not own, and need a second Telegram
   route. The Loki derived fields turn a trace_id into a link to the trace in
   OpenObserve's UI. `TempoTracesDropped` watches a counter of Tempo's own
   metrics-generator, which has no OpenObserve twin, so it stays until
   `tempo-removal`. Its job (warn when trace panels go quietly wrong) gains a
   Grafana alert on OpenObserve's Prometheus metrics: trace ingestion has
   stopped, or OpenObserve reports ingestion errors. Prometheus scrapes
   OpenObserve's `/metrics` for it
   (`deployments/infrastructure/services/prometheus.hcl`).
3. **Grafana's own OpenObserve login.** Grafana's Vault policy reads only
   `secret/data/default/grafana/*` (`deployments/infrastructure/machine_roles.tf`),
   and the infrastructure root applies before the applications root. So the
   infrastructure root owns the credential: a `random_password` written to
   `default/grafana/openobserve` in `deployments/infrastructure/secrets.tf`,
   passed to the grafana jobspec from `deployments/infrastructure/services.tf`.
   The applications root reads that path by its fixed name and creates a
   non-root OpenObserve user `grafana` with it through OpenObserve's users API
   (`deployments/applications/services.tf`, beside the OpenObserve job), with
   the lowest role the open-source build offers. Grafana never holds the root
   login. Every Grafana user is an Editor and an Infinity query can call any
   path under an allowed host, so `jsonData.allowedHosts` names the search
   path prefix (`http://<openobserve>:5080/api/default/_search`), not the bare
   host. On a fresh build the panels error until the applications root has
   made the user; the grafana job itself starts, because its secret exists.
4. **The log-to-trace link is armed, not live.** No service writes a
   `trace_id` into its logs yet (`grafana.hcl` comment,
   `.okf/components/observability-pipeline.md`), so O3 is checked with a
   hand-built log line pushed to Loki carrying the id of a real OpenObserve
   trace. Making a service log trace ids is out of scope.

The outcome that shows it worked: with OpenViking redeployed, the five
OpenViking panels in Grafana draw from OpenObserve with data from the last 24
hours, including OpenViking spans that now arrive through Alloy.

## Problems

- P1: OpenViking exports spans straight to Tempo at `192.168.2.47:4317`, and `scripts/check_openviking_config.py` refuses any other endpoint, so changing the trace store means editing a producer
- P2: The OpenViking trace panels, the log-to-trace links and the trace-drop alert in Grafana read only Tempo, so OpenObserve holds the traces but nobody can see or alert on them there

## Goals

- G1: Every span in the cluster reaches the trace store through the node-local Alloy, so the store can change without touching a producer
- G2: The operator reads and alerts on traces in OpenObserve with nothing lost from what Tempo shows today

## Outcomes

### O1: OpenViking exports traces to Alloy on 127.0.0.1:4319 and the config check requires that
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openviking/ov.conf.json`, `scripts/check_openviking_config.py`, `cli/tests/test_check_openviking_config.py`, `deployments/applications/services/dash/tiles.json`
- checked by: `uv run --directory cli pytest cli/tests/test_check_openviking_config.py` with a case that refuses `192.168.2.47:4317`, and OpenViking spans still arriving in OpenObserve after the redeploy
- seen by: calling code

### O2: The five OpenViking trace panels query OpenObserve through the Infinity datasource
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/grafana.hcl`, `deployments/infrastructure/services/grafana/openviking.json`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/secrets.tf`, `deployments/applications/services.tf`
- checked by: each of the five panels returning data for the last 24 hours in Grafana, and `just pre_commit` passing on the dashboard JSON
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

- R1: OpenObserve v1.2.0's traces stream cannot express the five OpenViking panels in SQL (count by `ov_retrieval.outcome`, p95 duration by span name, average `ov_retrieval.keyword_hits` and `ov_postgres.rows`), for example because span attributes are dropped, renamed past recognition or not numeric. Then part 2 has no replacement and Tempo cannot be removed. Settled by spike:tempo-to-openobserve/1: all five panels came back as SQL time series that matched; dotted attributes become underscored Utf8 columns, so averages need `CAST(... AS DOUBLE)`.
- R2: OpenObserve's Grafana datasource plugin cannot be installed and provisioned on Grafana 11.5.2, or cannot turn a SQL aggregate over a traces stream into a time series panel. Then the panels and alert must move to native OpenObserve dashboards and alerts, which changes where dashboards live and how alerts reach Telegram. Settled by spike:tempo-to-openobserve/2 and spike:tempo-to-openobserve/3: OpenObserve's plugin cannot read traces or alert, so the plan uses the signed Infinity datasource 3.7.1, which on Grafana 11.5.2 charted a traces SQL aggregate as a time series and fired a provisioned alert rule.
