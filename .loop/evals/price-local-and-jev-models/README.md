---
type: eval
title: 'Eval: price-local-and-jev-models'
description: 'Definition of done for price-local-and-jev-models: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:47:59+00:00'
slug: price-local-and-jev-models
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 855f73ca6a024947e8e28c76a5fd94934fed08f22f36d55a29012fe08300d134
  at: '2026-12-31T12:47:59+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The Mac's two models, Qwen4-35B-A3B-3bit and d1-2B-MLX-4bit, are priced at $0.
  Fails when: In model_pricing.json, no enabled definition's match_pattern matches Qwen4-35B-A3B-3bit or d1-2B-MLX-4bit, bare or with the local/ prefix; or a matching definition has an input or output price other than 0. The builder writes the test test_pricing_mac_models_are_free.
- r2: One definition matches Jev's aliases and every Jev version, and nothing else.
  Fails when: The number of definitions in model_pricing.json whose match_pattern matches is not exactly one, and the same one, for each of jev-latest, jev-preview, jev-1.13.0, jev-1.14.0, jev-1.16.0 and jev-2.0.0, bare and with the typesafe/ prefix; or that pattern matches jev, jev-mini, xjev-1.14.0 or a/b/jev-1.14.0. The builder writes the test test_pricing_one_definition_covers_every_jev_version.
- r3: Jev is priced at $0.042 per million input tokens, with free output.
  Fails when: The enabled Jev definition's input price is not $0.042 per million tokens in the unit OpenObserve multiplies by (4.2e-08 when the unit is dollars per token), or its output price is not 0, in any tier. The test asserts the literal number for the unit that r5 proves. The builder writes the test test_pricing_jev_is_at_list_price.
- r4: The push script sends the non-zero Jev price unchanged, and does not send it again on the next apply.
  Fails when: Against the fake OpenObserve with no stored definitions, the first run does not POST exactly one Jev definition whose body equals the entry in model_pricing.json; or a second run against what the first one stored sends any POST or PUT to the models API. The builder writes the test test_pricing_push_sends_the_jev_price_once.
- r5 (judgment): The price unit is proven against OpenObserve v1.2.0, not assumed.
  Fails when: No spike under .loop/spikes/price-local-and-jev-models/ shows openobserve/openobserve:v1.2.0 turning a known input token count and a known price into a cost, or its built-in definitions with the unit clear; or the unit it shows disagrees with the number test_pricing_jev_is_at_list_price asserts.
- r6: Both docs pages give Jev's list price and no longer say Typesafe keeps OpenObserve's built-in price.
  Fails when: docs/reference/monitoring.md or .okf/components/openobserve.md does not contain 0.042, or still has a sentence saying Typesafe keeps the built-in prices.
