---
type: verdict
title: 'Verdict: openobserve-ollama-models plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-ollama-models: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T12:56:29+00:00'
slug: openobserve-ollama-models
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Both listed risks are settled by spikes whose output answers them. I found no unlisted risk that breaks the design. One fact is wrong: O1's `touches` miss a test that O1's own change breaks. plan.split relies on `touches`, so that is a premise finding and the round fails until it is fixed.

## Checked

- R1, spike 1: stdout shows `GET /v1/models` on the openobserve key returning 200 with 27 `ollama/` ids, even though the key allows only deepseek today. So Bifrost filters that list by provider, not by `allowed_models`. Without a key it returns 401. That settles R1. It also means the push does not care whether the key change has applied yet.
- R2, spike 2: at the production digest, a scorer test naming `ollama/glm-5.3` gets a 400 from OpenObserve itself with "not available for provider 'Bifrost'". So `availableModels` is enforced and the push-time fill is needed. That settles R2.
- services.tf: `null_resource.bifrost_ready.triggers.endpoint` is `http://192.168.2.50:8080`, and the operator's machine already curls it in `bifrost_ready`. Passing that value also gives `terraform_data.openobserve_providers` an implicit dependency on Bifrost being up. The key reaches the push through `vault_kv_secret_v2.openobserve_bifrost`, so the existing ordering after `bifrost_virtual_key.openobserve` stays. The hermes and openviking keys already use ollama `["*"]`, and the hermes comment confirms the wildcard admits only catalog models, which matches what `/v1/models` lists.
- Decisions: 0055 and the others that mention virtual keys do not require the openobserve key to name one model. Only the key's own comment says so, and the plan replaces it.
- Problems, Goals and Outcomes against the prose: P1 and P2 are two separate causes, each fixed by one outcome. O1 as `support` fits, because spike 2 shows widening the key alone changes nothing a user can do. O2 `needs: O1` fits, because without the wider key Bifrost would refuse the newly listed models. Both docs pages named in O2 exist.
- The tests named in the plan: `test_bifrost_virtual_keys.py::test_openobserve_key_reaches_only_deepseek_v4_1_flash` and `test_openobserve_providers.py`.

## Findings

- p1: `test_file_default_model_is_allowed_on_the_openobserve_virtual_key` in `cli/tests/test_openobserve_providers.py` builds the set of allowed (provider, model) pairs and asserts `("ollama", "deepseek-v4.1-flash")` is in it. With `allowed_models = ["*"]` it fails. The prose does not say this test changes, and the file is listed only under O2. Shipped alone, O1 breaks the gate. Fix: add the file to O1's touches and say how the test changes. For example, it could accept `*` or a named default model. Or move it into O2's change, with the reason stated.

## Notes

Not findings, and building will answer them faster. If deepseek ever drops out of the catalog, the PUT may refuse a `defaultModel` that is missing from `availableModels`, because the empty-catalog guard does not cover that case. The catalog may also list models that do not answer chat. The plan's live check on one non-deepseek model covers that as far as it needs to.
