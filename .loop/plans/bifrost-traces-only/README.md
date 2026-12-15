---
type: plan
title: 'Plan: bifrost-traces-only'
description: Turn off Bifrost's own log store so prompts and replies are kept only in OpenObserve traces.
slug: bifrost-traces-only
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-15T05:47:26+00:00'
---

# bifrost-traces-only

## Intent

Bifrost keeps every prompt and reply twice: in its SQLite log store
(`logs_store` in `deployments/applications/services/bifrost/config.json`, on the
per-allocation `/app/data` volume) and in the traces its `otel` plugin sends
through Alloy to OpenObserve. A second copy is a second place personal data can
leak from, with its own access and its own retention.

In Bifrost v2.7.0 the two are separate. `client.enable_logging: false` stops the
logging plugin from loading (`transports/bifrost-http/server/plugins.go:275`
upstream), and the `otel` plugin keeps exporting. Budgets and rate limits use
the Postgres config store and keep working. The cost is an empty Logs page in
Bifrost's UI. The alternative to weigh when planning is
`client.disable_content_logging: true`, which keeps the Logs page and its
metadata and drops only the content. Keep content in the traces: the moderation
judge in `openobserve-moderation-judge` needs it, and `alloy-genai-redaction`
masks it.

It works when a chat call through Bifrost shows up in OpenObserve with its
`gen_ai.input.messages` and adds no row to Bifrost's logs.

Related: the prototype in
`.okf/prototypes/content-moderation-with-a-decision-model/` reads its real
traffic from OpenObserve, not from Bifrost's logs, so it loses nothing.
