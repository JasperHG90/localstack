---
type: eval
title: 'Eval: openobserve-ollama-models'
description: 'Definition of done for openobserve-ollama-models: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:58:15+00:00'
slug: openobserve-ollama-models
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.5
  hash: b10a151fe6718a927d7359ca8d2c079ca45f7a84825f66e1e96eeae56ab0e157
  at: '2026-12-11T12:58:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The openobserve Bifrost virtual key allows every ollama model: one ollama provider config with allowed_models ["*"] and key_ids ["*"], still after bifrost_ready.
  Fails when: the key names specific ollama models, adds another provider, or loses its depends_on on null_resource.bifrost_ready
- r2: bifrost.json keeps Bifrost as the default openai provider with defaultModel ollama/deepseek-v4.1-flash and carries no availableModels, and the key allows that default model (by * or by name).
  Fails when: the file changes its default, still lists availableModels, or the key does not admit the default model
- r3: The push script reads Bifrost's /v1/models with the openobserve key and sends availableModels as the catalog's ollama/ ids, sorted, dropping ids of other providers, on both create and update.
  Fails when: the pushed body's availableModels differs from the fake catalog's sorted ollama/ ids, or a non-ollama id gets through
- r4: The push fails, writing nothing to OpenObserve, when Bifrost's catalog holds no ollama models, when it lacks the file's defaultModel, or when the catalog call fails.
  Fails when: the script exits 0 in any of those cases, or POSTs or PUTs a provider
- r5: The Bifrost key reaches curl for the catalog call through stdin, never argv, and the key and root password appear in no command line and no output.
  Fails when: the key or password appears in any logged argv, stdout or stderr, or the catalog request did not carry the key from stdin
- r6: terraform_data.openobserve_providers passes Bifrost's address from null_resource.bifrost_ready.triggers.endpoint to the push script, besides the folder, loopback endpoint and key path.
  Fails when: the provisioner hardcodes Bifrost's address or does not pass the bifrost_ready endpoint
- r7 (judgment): Live after the targeted apply: GET /api/default/providers lists Bifrost as default with deepseek-v4.1-flash default and more than one ollama/ model in availableModels, and one POST /api/default/scorers/test naming a non-deepseek ollama model returns success with a numeric score through Bifrost on the openobserve key.
  Fails when: the provider lists one model or none, the default moved, or the scorer test on a non-deepseek ollama model fails
- r8 (judgment): .okf/components/openobserve.md and docs/how-to/add-an-llm-judge-in-openobserve.md say the provider offers every ollama model in Bifrost's catalog, filled at apply time, that OpenObserve enforces availableModels, and that deepseek-v4.1-flash stays the default.
  Fails when: either page still says deepseek is the only model, or omits the apply-time fill
