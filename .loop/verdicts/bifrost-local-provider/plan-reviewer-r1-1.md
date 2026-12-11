---
type: verdict
title: 'Verdict: bifrost-local-provider plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of bifrost-local-provider: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:17:29+00:00'
slug: bifrost-local-provider
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. The four listed risks are settled by spikes whose evidence answers them. These are the lowercase name, the allowed_requests field names and their default of false, the Vault policy path and field, and the byte order of virtual-key providers. One gap could still break the contract. The exact allowed_requests set is in the operator's screenshot and appears nowhere in the plan, so nobody downstream can build or check "exact" against it.

## Checked

- Spike 1: config.go lowercases provider names at lines 2068, 2144 and 2189. IsKnownProvider is an exact map lookup. This answers why the provider must be `local`.
- Spike 2: AllowedRequests is plain bools with no UnmarshalJSON. The JSON tags include `model_retrieve`, `decisions` and `live`.
- Spike 3: the nomad-workloads policy covers `secret/data/<ns>/<job>/*`, and the secret has `API_KEY`. This means no policy change and no Terraform-managed secret.
- Spike 4: the live API returns provider_configs in byte order, so `local` goes between `gemini` and `ollama`. This matches the existing comment on the hermes key in services.tf.
- Code: the embark block in services/bifrost/config.json is the model to copy (timeout 60, retries 2, allow_private_network). The bifrost.hcl template fills env vars from `${..._secret}` template vars, which is why O1 touches services.tf. Only `hermes` and `openviking` allow embark with "*" (lines 1118 and 1139). `cli/tests/test_bifrost_virtual_keys.py` exists.
- Facts: P1/O1 and P2/O2 match the prose. O2 needs O1 and is support. O1's touches cover the template variable in services.tf.

## Findings

- p1: the exact allowed_requests set (ON and OFF keys) is not written into the plan. The screenshot it comes from is not in the repo, so the "exact allowed_requests" test has no recorded source to be built or reviewed against.

## Notes

Not a finding: "*" on a virtual key admits only models in Bifrost's catalog. Whether `local/<model>` resolves depends on the provider's list_models being on. The build or the operator's check after apply will show this.
