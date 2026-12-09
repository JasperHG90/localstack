---
type: plan
title: 'Plan: bifrost-genai-traces'
description: Turn on Bifrost's OTel plugin, pointed at Alloy on loopback, so every LLM call it proxies lands in OpenObserve as gen_ai spans.
slug: bifrost-genai-traces
depends_on: [openobserve-alloy-traces]
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:49:02+00:00'
---

# bifrost-genai-traces

Relayed from: none

## Intent

Split from `mlflow-to-openobserve` by plan.split; it needs
`openobserve-alloy-traces` first. Bifrost 2.7.0
(`deployments/applications/services/bifrost.hcl`, on radxa) sends no traces
anywhere today. Turn on its OTel plugin (gen_ai spans, `trace_type:
genai_extension` per the operator's research, to verify against 2.7.0)
pointed at Alloy's loopback receiver. The outcome: one call made with
`scripts/bifrost_smoke.py` shows up in OpenObserve's LLM view.

spike:bifrost-genai-traces/1 showed the shape that works: a top-level
`plugins` entry `{"enabled": true, "name": "otel", "config": {"service_name":
"bifrost", "collector_url": "127.0.0.1:4319", "trace_type":
"genai_extension", "protocol": "grpc", "insecure": true}}`, Bifrost on the
host network beside Alloy. Each call makes 26 spans: 24 `plugin.*` hook spans
and 2 that both carry the gen_ai fields (the root server span and the
generation span), so OpenObserve's LLM view counts every call twice. The
builder tries the plugin's `disable_root_span_content`, `plugin_span_filter`
and `export_overhead_spans` settings to keep one gen_ai span per call and drop
the hook spans; if none works, the double count is recorded in
`.okf/components/openobserve.md` and the plan still ships. Sessions stay
empty (no session id is sent), which is accepted. Bifrost keeps plugin
config in its Postgres store. spike:bifrost-genai-traces/4 showed an otel
entry added to config.json turns the plugin on against a store that already
holds data (row `otel|t`, "plugin status: otel - active"). Deleting the entry
later does not turn it off: the stored row keeps it running. Turning it off
takes `enabled: false` in the entry, so a test pins the entry as present with
`enabled: true`, and `.okf/components/openobserve.md` records how to turn it
off. The builder still confirms the plugin is live after the apply.

## Problems

- P1: LLM calls through Bifrost leave no trace

## Goals

- G1: Every LLM call through Bifrost is traced without app changes

## Outcomes

### O1: Bifrost emits gen_ai spans to Alloy for every proxied call
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/bifrost.hcl`, `deployments/applications/services.tf`
- checked by: a test that Bifrost's config enables the OTel plugin pointed at Alloy's loopback receiver, and a smoke call seen in OpenObserve's LLM view
- seen by: operator

## Could invalidate this plan

- R1: Bifrost 2.7.0's OTel plugin may not emit spans with gen_ai attributes OpenObserve's LLM view reads, or may not export over OTLP to a plain loopback endpoint. Settled by spike:bifrost-genai-traces/1: both gRPC and HTTP to loopback work, and the LLM Insights query returns the call.
- R2: Production Bifrost keeps its config in a Postgres store that already holds data, so a `plugins` entry added to config.json may be ignored and the plugin never start. Settled by spike:bifrost-genai-traces/4: the entry turns the plugin on against an existing store; only `enabled: false` (or `source_of_truth: "config.json"` without it) turns it off.
