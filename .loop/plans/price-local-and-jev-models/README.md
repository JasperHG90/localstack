---
type: plan
title: 'Plan: price-local-and-jev-models'
description: "OpenObserve prices the models on the Mac at $0 and Jev at its list price, so its data health panel stops reporting unpriced models."
slug: price-local-and-jev-models
tags:
- plan
epic: null
depends_on: []
priority: 2
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:29:03+00:00'
---

# price-local-and-jev-models

Relayed from: none

## Intent

On 2026-12-31 OpenObserve's AI data health panel reported three unpriced models: 1,348 spans and 30.9
million tokens. `deployments/applications/openobserve/gen_ai/model_pricing.json` has no entry for
them:

- `Qwen4-35B-A3B-3bit` and `d1-2B-MLX-4bit` run on the operator's Mac and cost nothing per token.
  They get a $0 entry, as embark's models have.
- `jev-1.14.0` is what the provider answers when a caller asks for `jev-latest`. The docs say Jev
  keeps OpenObserve's built-in price, but no Jev call with tokens was priced in the last 30 days,
  under any version. It gets one entry that matches `jev-latest`, `jev-preview` and every
  `jev-<version>`, at the provider's list price: $0.042 per million input tokens and free output,
  as several price pages gave it on 2026-12-31. The builder confirms it on the provider's own page,
  and confirms from OpenObserve's built-in definitions whether a price is per token or per million.

The docs that say Jev has a built-in price are corrected. Spans stored before the push stay unpriced.

The panel's other three warnings stay, because nothing is wrong behind them. Spans of zero length
are the tool-call rows that `tool_calls.sql` writes without a duration. Spans without a session id
are mostly the guard, embeddings and OpenViking, which hold no conversation. The three without an
agent name are calls the gateway refused with 403.

It works when, after the apply, new calls to these models show the status `free` or a cost.

## Problems

- P1: OpenObserve counts 30.9 million tokens of the Mac's models and Jev as unpriced, so its cost figures and data health panel are wrong.

## Goals

- G1: Every model the gateway served in the last day has a price in OpenObserve.

## Outcomes

### O1: The Mac's two models are priced at $0 and every Jev version at its list price, and the docs say so
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/gen_ai/model_pricing.json`, `cli/tests/test_openobserve_agent_mapping.py`, `docs/reference/monitoring.md`, `.okf/components/openobserve.md`
- checked by: pytest on the patterns and prices; after the apply, the cost status of new spans
- seen by: operator

## Could invalidate this plan

- none
