---
type: eval
title: 'Eval: openobserve-model-provider'
description: 'Definition of done for openobserve-model-provider: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:21:34+00:00'
slug: openobserve-model-provider
signoff:
  signer: delegated:jasperginn@gmail.com/openobserve-model-provider-builder
  hash: c28aa7bb20c028f0e3eeb6c303c703cbfc9ae7b44f54bb293085963a8b1325d3
  at: '2026-12-11T11:21:34+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O2: deployments/applications/openobserve/providers/bifrost.json defines one provider named Bifrost, providerType openai, defaultModel ollama/deepseek-v4.1-flash, availableModels exactly [that model], isDefault true, and no authConfig or endpoint; that model is in the allowed_models of bifrost_virtual_key.openobserve
  Fails when: any of those fields differs, the file carries a key or an endpoint, or the default model is not allowed on the openobserve virtual key
- r2: O2: services.tf runs scripts/openobserve_push_providers.sh from a terraform_data on every apply (triggers_replace = timestamp()) after nomad_job.openobserve, passing the providers folder, the loopback endpoint http://127.0.0.1:18080/v1 and the name of a vault_kv_secret_v2 at default/openobserve/bifrost that secrets.tf fills with bifrost_virtual_key.openobserve.value
  Fails when: no such terraform_data exists, it does not run on every apply or wait for nomad_job.openobserve, an argument is missing, or the secret does not carry the openobserve virtual key
- r3: O2: against a fake OpenObserve, the push script POSTs a missing provider with the file's fields plus the endpoint and authConfig.api_key from Vault, PUTs /providers/{id} for an existing one of the same name without a second POST, leaves other providers alone, and the Bifrost key and root password never reach a command line or its output
  Fails when: a missing provider is not created, an existing one is POSTed again or not PUT, a body lacks the endpoint or the key, another provider is touched, or the key or password appears in argv, stdout or stderr
- r4: O1: services/openobserve.hcl sets ZO_SSRF_ALLOW_LOOPBACK = "true", declares static port 18080, and runs a sidecar socat task (image pinned by digest) listening on 127.0.0.1:18080 and forwarding to the Bifrost address and port services.tf reads from data.consul_service.bifrost
  Fails when: the setting, the port, the sidecar, its loopback bind, its digest pin or the Consul-sourced target is missing
- r6: O3: services/openfga.hcl sets OPENFGA_AUTHN_METHOD=preshared in its server task with OPENFGA_AUTHN_PRESHARED_KEYS from a Vault template, services/openobserve.hcl sets O2_OPENFGA_AUTH_METHOD=api_token and renders O2_OPENFGA_API_TOKEN from Vault, and secrets.tf writes one random_password to both jobs' Vault prefixes
  Fails when: OpenFGA runs without preshared auth, the key reaches either jobspec as a literal, OpenObserve does not send it, or the two Vault copies do not come from the same random_password
- r5 (judgment): Live, after the apply: OpenFGA /stores on orangepi4a answers 401 without the key while OpenObserve serves its API; GET /api/default/providers lists Bifrost with isDefault true and endpoint on 127.0.0.1:18080; one POST /api/default/scorers/test LLM judge with a numeric score config returns success with a numeric valueNumeric; Bifrost's logs show that call on the openobserve virtual key as ollama/deepseek-v4.1-flash
  Fails when: OpenFGA answers a keyless call, the provider is missing or not default, the judge returns no numeric score, or Bifrost has no matching log entry on the openobserve key
