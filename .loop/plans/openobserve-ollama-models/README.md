---
type: plan
title: 'Plan: openobserve-ollama-models'
description: Let OpenObserve's Bifrost provider and its virtual key use every Ollama model Bifrost serves, with the list read from Bifrost's catalog on each apply.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:53:21+00:00'
slug: openobserve-ollama-models
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-ollama-models

Relayed from: none

## Intent

The operator (2026-12-11): "Currently, openobserve only allows deepseek, but
it should allow all ollama models". Ticket openobserve-model-provider left two
limits, and both must go:

- `bifrost_virtual_key.openobserve` in
  `deployments/applications/services.tf` allows only ollama
  `deepseek-v4.1-flash`. It becomes `allowed_models = ["*"]`, the form the
  hermes and openviking keys use for ollama. The wildcard admits exactly
  Bifrost's catalog models.
- `deployments/applications/openobserve/providers/bifrost.json` lists only
  `ollama/deepseek-v4.1-flash` in `availableModels`, and OpenObserve enforces
  that list: a scorer naming an unlisted model gets a 400 from OpenObserve
  before any call (spike:openobserve-ollama-models/2). So widening the key
  alone changes nothing a user can do.

`scripts/openobserve_push_providers.sh` fills `availableModels` at apply time
from Bifrost's live catalog, so the list never goes stale: it GETs
`/v1/models` on Bifrost with the openobserve key and keeps the ids that start
with `ollama/`, sorted. That call lists all 27 ollama catalog models whatever
the key's `allowed_models` say (spike:openobserve-ollama-models/1). The key
reaches curl through stdin (`curl -K -`), never argv, the same rule the
script keeps for the root login. Bifrost's address is
`null_resource.bifrost_ready.triggers.endpoint`, passed as a new argument
(the deploy token's Consul policy cannot read `bifrost`); the push runs on the
operator's machine like `bifrost_ready` itself, so it reaches Bifrost's LAN
address directly. An empty catalog fails the apply, and so does a catalog
without the file's `defaultModel`, with a message naming it, so a model
dropped upstream fails clearly instead of as an OpenObserve 400. `bifrost.json` drops its
`availableModels` and keeps `defaultModel: ollama/deepseek-v4.1-flash`.

`cli/tests/test_openobserve_providers.py` gains a fake Bifrost catalog in its
curl stand-in: the pushed body carries the catalog's ollama ids, a non-ollama
id is dropped, an empty catalog fails the push, and the key stays off every
command line. `cli/tests/test_bifrost_virtual_keys.py` pins the key to
ollama `*`, and `test_file_default_model_is_allowed_on_the_openobserve_virtual_key`
in `cli/tests/test_openobserve_providers.py`, which today looks for the
literal pair `("ollama", "deepseek-v4.1-flash")`, accepts `*` or the named
model for the default model's provider, so the key change alone keeps the
gate green. `.okf/components/openobserve.md` and
`docs/how-to/add-an-llm-judge-in-openobserve.md` say the provider offers
every ollama model and that availableModels is enforced.

How to tell it worked: after the apply, `GET /api/default/providers` lists
Bifrost with more than one `ollama/` model and deepseek as default, and one
`POST /api/default/scorers/test` naming a non-deepseek ollama model scores
through Bifrost on the openobserve key.

## Problems

- P1: The openobserve Bifrost key allows only ollama/deepseek-v4.1-flash, so Bifrost refuses any other model OpenObserve asks for
- P2: OpenObserve's Bifrost provider lists only ollama/deepseek-v4.1-flash, and OpenObserve refuses a scorer on any model outside that list

## Goals

- G1: OpenObserve's LLM judges and scorers can use every Ollama model Bifrost serves, with the list refreshed on every apply and deepseek-v4.1-flash still the default

## Outcomes

### O1: The openobserve virtual key allows every ollama model
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `cli/tests/test_bifrost_virtual_keys.py`, `cli/tests/test_openobserve_providers.py`
- checked by: a test pinning ollama `allowed_models = ["*"]` on the key, the default-model test accepting `*`, and the live scorer test on a non-deepseek model
- seen by: nobody

### O2: Every apply registers the provider with every ollama model in Bifrost's catalog
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `scripts/openobserve_push_providers.sh`, `deployments/applications/openobserve/providers/bifrost.json`, `deployments/applications/services.tf`, `cli/tests/test_openobserve_providers.py`, `.okf/components/openobserve.md`, `docs/how-to/add-an-llm-judge-in-openobserve.md`
- checked by: the push script against a fake OpenObserve and a fake Bifrost catalog in `cli/tests/test_openobserve_providers.py`, and live: the provider lists more than one ollama model and a scorer on a non-deepseek model scores
- seen by: operator

## Could invalidate this plan

- R1: Bifrost's `/v1/models` might refuse the openobserve key, list only the key's allowed models, or hold no ollama ids, so the push could not read the catalog with that key. Settled by spike:openobserve-ollama-models/1: it answers 200 with 27 `ollama/` ids on the key today, filtered by provider but not by `allowed_models`, and 401 without a key.
- R2: If OpenObserve did not enforce availableModels, the push-time list would be cosmetic and the key change alone would do. Settled by spike:openobserve-ollama-models/2: at the production digest a scorer naming an unlisted model gets 400 `Model ... is not available for provider 'Bifrost'`.
