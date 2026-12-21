---
type: eval
title: 'Eval: bifrost-guard-plugin'
description: 'Definition of done for bifrost-guard-plugin: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T19:15:15+00:00'
slug: bifrost-guard-plugin
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: c7c0b0b61e79e44b70a05692388959029f25189ec669beaa9d8f4473c097cefd
  at: '2026-12-17T19:15:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The rendered gateway config masks every one of the twelve listed formats, at the start of a text, after a space, and after an escaped newline or tab in JSON text.
  Fails when: an invented value of any listed format is still in the text after the rendered patterns are applied
- r2: Masking a secret inside JSON arguments leaves valid JSON in which only the secret changed.
  Fails when: the masked arguments do not parse, or any other text in them differs from the original
- r3: Ordinary text passes unchanged: timestamps, commit hashes, image digests, shell variables and names such as task-or-.
  Fails when: a rendered pattern matches any of the near misses
- r4: One request guard under llm.policies covers every model, with action mask and the scopes systemPrompt, messages, toolOutput and toolInput.
  Fails when: the action is not mask, a scope is missing, there is more than one guard, or a pattern holds a marker a template pass would fill in
- r5: Each trace span says whether the guard masked the call.
  Fails when: the tracing attributes hold no attribute that reads the guardrails result for a mask action
- r6 (judgment): On the real agentgateway image, the guard and span attribute rendered from gateway.yaml keep an invented Vault token from the provider in a message, a tool result and a tool argument, leave a clean call unchanged, and mark only the masked call's span.
  Fails when: the reviewer runs the rendered guard on the real image and the token reaches the fake provider, the clean call changes, or the span attribute is wrong for either call
- r7 (judgment): The gateway reference page says what is masked, what is not, and how to find a masked call, and the component page says why it masks rather than rejects.
  Fails when: a known gap of the plan or the build notes in the round 3 verdict is missing from both pages, or a page claims more than the guard does
