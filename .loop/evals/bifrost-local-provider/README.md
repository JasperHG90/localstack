---
type: eval
title: 'Eval: bifrost-local-provider'
description: 'Definition of done for bifrost-local-provider: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:17:03+00:00'
slug: bifrost-local-provider
signoff:
  signer: delegated:jasperginn@gmail.com/bifrost-local-provider-agent
  hash: 33f9203157c9b52535ee8dcdb7b80919b941519599d08cbb86619ce791f72ae2
  at: '2026-12-11T18:17:03+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: config.json declares the custom provider `local`: base_url http://192.168.2.8:8080, allow_private_network true, embark's timeout and retries, base_provider_type openai, and allowed_requests with exactly the 13 screenshot operations true and nothing else true
  Fails when: the provider is missing or named other than `local`, any of those network or base-type values differs, an ON operation is not true, or any other allowed_requests key is true
- r2: the `local` provider's key value is env.LOCAL_API_KEY, and the bifrost.hcl template sets LOCAL_API_KEY from field API_KEY of a secret path services.tf passes as default/bifrost/olmx-local, with no Terraform resource writing that path
  Fails when: the key value names another variable, the template does not fill LOCAL_API_KEY from .Data.data.API_KEY of the passed secret, the path passed is not default/bifrost/olmx-local, or a vault_kv_secret_v2 in the applications root names default/bifrost/olmx-local
- r3: every bifrost_virtual_key in services.tf that allows embark with "*" also allows local with "*" and key_ids "*", and lists its providers in byte order
  Fails when: such a key lacks a local entry with allowed_models ["*"] and key_ids ["*"], or its provider list is not in byte order, or fewer than two keys allow embark with "*"
- r4 (judgment): .okf/components/bifrost.md describes the local provider, its Vault path, why it is named lowercase local, and which virtual keys allow it
  Fails when: the page omits the local provider, its secret path, the lowercase naming reason, or the keys that allow it
