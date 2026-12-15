---
type: plan
title: 'Plan: alloy-genai-redaction'
description: Mask secrets and structured personal data in Bifrost's gen_ai span attributes in Alloy before they reach OpenObserve.
slug: alloy-genai-redaction
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-15T05:47:30+00:00'
---

# alloy-genai-redaction

## Intent

Bifrost's chat spans carry full prompts and replies in `gen_ai.input.messages`
and `gen_ai.output.messages`, and OpenObserve keeps them 30 days
(`ZO_COMPACT_DATA_RETENTION_DAYS` in
`deployments/applications/services/openobserve.hcl`). The
`otelcol.processor.transform "openobserve"` block in
`deployments/infrastructure/services/alloy.hcl` deletes those keys only from
Bifrost's root SERVER span, to stop token counts doubling. Child spans keep
everything.

Add OTTL `replace_all_patterns` statements on those attributes, for every
Bifrost span, that mask what a pattern finds reliably: private key blocks, cloud
and Git host tokens, Vault tokens, JWTs, card numbers, IBANs, Dutch phone
numbers and email addresses. Alloy cannot run checksums such as Luhn, mod-97 or
the BSN 11-proef, so it masks a little too much. For a log copy that is the
right way round.

The prototype `.okf/prototypes/content-moderation-with-a-decision-model`
recommends patterns for secrets and structured personal data: a pattern gives
the same answer each time and costs nothing, while the decision model scored a
fake AWS key 0.66, close to its 0.5 threshold, and 0.49 in a rejected variant.

It works when a test call carrying an invented key and IBAN reaches OpenObserve
with both masked and the rest of the message intact.
