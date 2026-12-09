---
type: eval
title: 'Eval: bifrost-genai-traces'
description: 'Definition of done for bifrost-genai-traces: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:58:51+00:00'
slug: bifrost-genai-traces
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 5bbc54e1b6bdccd08c22f1fc8060c828c3af91778fab11362e762e764413091d
  at: '2026-12-09T19:58:51+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Bifrost's rendered config.json has a top-level plugins entry named otel with enabled true, protocol grpc, collector_url 127.0.0.1:4319 (Alloy's loopback OTLP gRPC receiver), service_name bifrost and trace_type genai_extension, and Bifrost still runs on the host network
  Fails when: the otel entry is missing, disabled, names another endpoint or protocol, or the job leaves the host network
- r2: repo hooks, the CLI suite and the knowledge bundle pass, and .okf/components/openobserve.md says the plugin is turned off with enabled false, not by deleting the entry
  Fails when: just pre_commit, the CLI suite or kmctl check fails, or the page does not say how to turn the plugin off
- r3 (judgment): after the apply, Bifrost on radxa logs the otel plugin as active, one call made with scripts/bifrost_smoke.py appears in OpenObserve's LLM Insights with its model and token counts, and the builder records whether each call is counted once or twice and which plugin settings were tried
  Fails when: the plugin is not active after the apply, the smoke call is missing from LLM Insights, or the double-count result is not recorded
