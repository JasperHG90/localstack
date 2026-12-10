---
type: plan
title: 'Plan: openobserve-log-trace-links'
description: A JSON log line's trace_id lands as a column in OpenObserve's nomad log stream, so OpenObserve's log view links it to the trace as Grafana's Loki datasource does.
slug: openobserve-log-trace-links
epic: grafana-to-openobserve
depends_on: [openobserve-logs]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:33:07+00:00'
---

# openobserve-log-trace-links

Relayed from: none

## Intent

Split out of `openobserve-logs` by plan.split on 2026-12-09. Grafana's Loki
datasource (`deployments/infrastructure/services/grafana.hcl`,
`derivedFields`) turns `"trace_id":"<32 hex>"` in a JSON body into a link to
OpenObserve's trace view at query time. Loki parses nothing at ingest, and
Alloy has no `stage.json`. Once `openobserve-logs` sends alloc-file lines to
OpenObserve's `nomad` stream, the body lands there as a plain string in
`body` (spike:openobserve-logs/1), so OpenObserve's log view has no
`trace_id` to link.

This ticket lifts `trace_id` into a column on the OpenObserve leg only. In
`deployments/infrastructure/services/alloy.hcl`, the `nomad_alloc` source's
OpenObserve entry in `forward_to` points at a new `loki.process` component
instead of straight at the `nomad` stream's `otelcol.receiver.loki`. That
component runs `stage.json` to extract `trace_id` and `stage.labels` to set
it as a label, then forwards to the same receiver. `otelcol.receiver.loki`
turns every label into a column, as it does for `task` and `host`. A line
that is not JSON, or has no `trace_id`, passes through unchanged with no
label. A JSON line with `"trace_id":""` lands with an empty `trace_id`
(spike:openobserve-log-trace-links/1). No stage drops it: OpenObserve shows
the trace button only for a non-empty value, so an empty one costs nothing.
The Loki leg (`loki.write.default`) stays unparsed and unchanged, so
Loki gets no high-cardinality label. The source keeps its label
`loki.source.file "nomad_alloc"`, so its read positions survive
(`openobserve-logs`, Intent 6).

Alloy over an OpenObserve ingest function: the parse is then Alloy config in
git, pinned by `cli/tests/test_alloy.py` and shipped by the job's existing
apply. An ingest function lives in OpenObserve's own database and would need
another push-on-apply script like the dashboards'. Journald lines are left
out: Grafana's JSON matcher reads Loki's alloc-file lines, and no unit writes
trace ids to journald.

A column alone shows no link. OpenObserve v1.2.0's log detail shows "View
Trace" for a row whose `trace_id` column is set only when service streams
are off (spike:openobserve-log-trace-links/2). The org setting
`trace_id_field_name` already defaults to `trace_id`, and no `span_id` is
needed. So the OpenObserve job in
`deployments/applications/services/openobserve.hcl` gains
`O2_SERVICE_STREAMS_ENABLED = "false"` in its `env`. The cost: it turns off
service streams, so the log detail loses its "Correlated logs/metrics/traces"
tabs. Those tabs need a log row matched to a service, which a `nomad` row
has no identity for, and nothing here uses them today. Other side effects
of the setting were not measured.

No service writes trace ids into its logs yet, so the link is armed, as
Grafana's is.

The outcome that shows it worked: a JSON line with a known `trace_id` from a
test allocation shows a `trace_id` column in the `nomad` stream, and its log
detail in OpenObserve shows "View Trace", which opens that trace.

## Problems

- P1: A trace id inside a JSON log line is only a link in Grafana, which parses it at query time, so OpenObserve's log view shows no trace link

## Goals

- G1: A log line carrying a trace id links to its trace in OpenObserve's log view, as it does in Grafana

## Outcomes

### O1: A JSON log line's `trace_id` lands as a column in the `nomad` stream and OpenObserve's log view links it to the trace
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`, `deployments/applications/services/openobserve.hcl`, `cli/tests/test_openobserve.py`
- checked by: `uv run --directory cli pytest cli/tests/test_alloy.py cli/tests/test_openobserve.py` (the OpenObserve job sets `O2_SERVICE_STREAMS_ENABLED = "false"`; the `nomad_alloc` source forwards to `loki.write.default` and to a `loki.process` with `stage.json` and `stage.labels` for `trace_id`, which forwards to the `nomad` stream's `otelcol.receiver.loki`; `loki.write.default` is byte for byte as before; the source keeps its label); after the apply, a JSON line with a known 32-hex `trace_id` from a test allocation found in the `nomad` stream with a `trace_id` column, and its log detail showing "View Trace", which opens that trace
- seen by: operator

### O2: The monitoring reference and the knowledge bundle say where a log line's trace link comes from in OpenObserve
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/reference/monitoring.md`, `.okf/components/observability-pipeline.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve Enterprise v1.2.0's log view may not link a `trace_id` column to its trace view, or only with a setting, a `span_id` column or a named traces stream this plan does not provide. Settled by spike:openobserve-log-trace-links/2 with the setting this plan adds: the UI shows "View Trace" for a row with a `trace_id` only when `O2_SERVICE_STREAMS_ENABLED` is `false`, which `openobserve.hcl` does not set today; `trace_id_field_name` defaults to `trace_id`, no `span_id` is needed, and the route's lookup in the `default` traces stream found the trace. The cost is the service-streams "Correlated" tabs in log details. Limits: the rule was read from the served UI bundle and checked against the API, not clicked in a browser.
- R2: The plan assumes a label that `loki.process` adds with `stage.labels` reaches OpenObserve as a top-level `trace_id` column through `otelcol.receiver.loki`. Settled by spike:openobserve-log-trace-links/1: a JSON line's 32-hex `trace_id` landed as a top-level column only on the processed path, lines without one landed with none, every body was unchanged, OpenObserve did not lift `trace_id` by itself, and the fan-out `loki.write` got every line with no `trace_id` label. `"trace_id":""` lands as an empty string, which the plan keeps. Limits: local docker, one run, 5 lines.
