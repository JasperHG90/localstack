---
type: plan
title: 'Plan: bifrost-local-provider'
description: Add the operator's local OpenAI-compatible LLM server to Bifrost as the custom provider local, keyed from Vault and allowed on the hermes and openviking virtual keys.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:13:12+00:00'
slug: bifrost-local-provider
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# bifrost-local-provider

Relayed from: none

## Intent

The operator runs an OpenAI-compatible LLM server on the LAN at
`http://192.168.2.8:8080` and added it to Bifrost by hand in the UI. This
ticket moves it into `deployments/applications/services/bifrost/config.json`
as a custom provider modelled on `embark`: `base_provider_type` openai,
`allow_private_network` true, embark's timeout (60 s) and retries (2), and a
key read from the env var `LOCAL_API_KEY`, which the template in
`deployments/applications/services/bifrost.hcl` fills from Vault
`default/bifrost/olmx-local` field `API_KEY`. That secret is seeded by hand
and stays out of Terraform. `allowed_requests` matches the operator's UI
screenshot. These 13 are true: `list_models`, `model_retrieve` (the
screenshot's "retrieve model"), `text_completion`, `text_completion_stream`,
`chat_completion`, `chat_completion_stream`, `responses`, `responses_stream`,
`responses_retrieve`, `responses_delete`, `responses_cancel`,
`responses_input_items`, `count_tokens`. These are written as false: `speech`,
`speech_stream`, `transcription`, `transcription_stream`, `image_generation`,
`image_generation_stream`, `image_edit`, `image_edit_stream`,
`image_variation`, `decisions`, `live`, `embedding`, `rerank`. Every other
key is left out, which Bifrost reads as false. The live hand-made entry also
has `rerank`, `ocr`, `passthrough`, `passthrough_stream`,
`websocket_responses` and the seven `video_*` keys on; the screenshot did not
show them, so they stay off and the report to the operator names them.
`list_models` must be on, because a virtual key's "*" admits only models in
the provider's catalog. The `hermes` and `openviking` virtual keys in
`deployments/applications/services.tf`, the two Terraform keys that allow
embark with "*", also allow the new provider with "*".

The provider is named `local`, not `Local`: Bifrost lowercases every
config.json provider name (spike:bifrost-local-provider/1). The outcome is
that after the apply Bifrost lists a provider `local` with this config, and
`cli/tests/test_bifrost_router.py` and `cli/tests/test_bifrost_virtual_keys.py`
pin it.

## Problems

- P1: The local LLM server is configured only by a hand-made UI entry, which config.json does not declare and Terraform cannot reproduce.
- P2: No Terraform-managed virtual key can reach the local server.

## Goals

- G1: The local LLM server is a provider declared in the repo, keyed from Vault, that the hermes and openviking keys can call.

## Outcomes

### O1: config.json declares the custom provider local, keyed from Vault
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/bifrost/config.json`, `deployments/applications/services/bifrost.hcl`, `deployments/applications/services.tf`, `cli/tests/test_bifrost_router.py`, `.okf/components/bifrost.md`
- checked by: a test in cli/tests/test_bifrost_router.py asserting the provider's base_url, network flags, base type, exact allowed_requests and the env var the template fills from default/bifrost/olmx-local
- seen by: operator

### O2: The hermes and openviking virtual keys allow local with "*"
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `deployments/applications/services.tf`, `cli/tests/test_bifrost_virtual_keys.py`
- checked by: a test in cli/tests/test_bifrost_virtual_keys.py asserting every key that allows embark with "*" also allows local with "*", in byte order
- seen by: calling code

## Could invalidate this plan

- config.json cannot keep the name `Local`: Bifrost v2.7.0 lowercases config.json provider names, and prefixes are case-sensitive. Settled by naming the provider `local`; callers use `local/<model>` (spike:bifrost-local-provider/1).
- The operator's toggle names might not match Bifrost's schema. Settled: all match except `retrieve_model`, which is `model_retrieve`, and an omitted key is false (spike:bifrost-local-provider/2).
- The bifrost job might not be allowed to read `default/bifrost/olmx-local`. Settled: the workload policy covers `default/bifrost/*` and the secret has `API_KEY` (spike:bifrost-local-provider/3).
- A virtual key whose provider list is out of Bifrost's order fails the post-apply check. Settled: the API returns byte order, so `local` goes between `gemini` and `ollama` (spike:bifrost-local-provider/4).
