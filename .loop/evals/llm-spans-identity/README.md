---
type: eval
title: 'Eval: llm-spans-identity'
description: 'Definition of done for llm-spans-identity: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T12:38:35+00:00'
slug: llm-spans-identity
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 692f0e69ff3e98dc9757910d3f1987a584182bcc26f0f48c25a7a3f0fd760967
  at: '2026-12-10T12:38:35+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: the OpenObserve trace exporter in deployments/infrastructure/services/alloy.hcl is fed by an otelcol.processor.transform holding spike:llm-spans-identity/6's two statements in order: copy session.id into gen_ai.conversation.id on bifrost SERVER spans only when gen_ai.conversation.id and traceloop.association.properties.session_id are both absent, then delete the is_llm_trace keys on bifrost SERVER spans unless bifrost.error.type starts with policy_; Tempo is still fed by the batch processor directly
  Fails when: the transform is missing or not on the OpenObserve leg, either statement or the traceloop or policy_ clause differs or is missing, the order is reversed, or Tempo is fed through the transform
- r2: O2: the bifrost otel plugin entry sets apply_trace_dimensions_to_child_spans true, and the Hermes bifrost provider plugin sends x-bf-dim-traceloop.association.properties.session_id with the session id when one is given and no header without one
  Fails when: the setting is missing or false, or the Hermes header is missing, misnamed, holds another value or appears without a session id
- r3: O3: run against a fake OpenObserve, scripts/openobserve_push_genai_settings.sh pushes model prices even when the agent mapping already matches, creates a missing definition (accepting 201), updates one that differs, leaves a matching one alone, and keeps the root password off command lines; every pattern in deployments/applications/openobserve/gen_ai/model_pricing.json matches its model's whole name with an optional provider/ prefix and every tier price is 0, covering the six Ollama Cloud models plus embedding and reranker
  Fails when: a price push is skipped, a 201 counts as failure, a matching definition is rewritten, the password appears in argv, or a pattern, price or model is wrong or missing
- r4: O5: scripts/claude_bifrost_session.sh, run against a fake claude later on PATH, adds one x-bf-dim-traceloop.association.properties.session_id line with a fresh UUID to ANTHROPIC_CUSTOM_HEADERS, keeps headers already set, differs between two launches, passes arguments through, and never runs itself again
  Fails when: the header is missing, duplicated, not a UUID, the same across launches, existing headers are lost, arguments change, or the wrapper recurses
- r5: O4: gates pass and the docs say how LLM spans, sessions and prices reach OpenObserve, how to install the wrapper, and that a new Ollama model needs an entry in model_pricing.json
  Fails when: just pre_commit, the cli tests or kmctl check fails, or no page in docs/ or .okf/components/openobserve.md names model_pricing.json and the wrapper
- r6 (judgment): after the applies, for the same traffic the AI data health panel counts one LLM span per call; a Hermes chat and a wrapped Claude Code launch each show in Sessions filtered by their agent with tokens; the agent and session warnings fall to calls with no session (OpenViking, title calls, refusals); the unpriced warning clears for spans after the push; Ollama Cloud answers with the model name it was asked for
  Fails when: calls still count twice, either session is missing or shows twice, the warnings stay near 50% and 98% for new traffic, priced models still show unpriced, or Ollama returns a different model name that the patterns miss
