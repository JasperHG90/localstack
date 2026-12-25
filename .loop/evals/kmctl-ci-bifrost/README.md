---
type: eval
title: 'Eval: kmctl-ci-bifrost'
description: 'Definition of done for kmctl-ci-bifrost: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T10:23:38+00:00'
slug: kmctl-ci-bifrost
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5-5
  hash: 5fd365854da60fe1610a040075c606e86d5861793940d1640e9cefc92c90b8db
  at: '2026-11-29T10:23:38+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: deployments/applications/services.tf declares bifrost_virtual_key.kmctl_ci named kmctl-ci with exactly one provider config: provider ollama, allowed_models exactly deepseek-v4.1-flash, gemma4:31b and inkling-2-small, key_ids ["*"], and it depends on null_resource.bifrost_ready
  Fails when: the resource is missing, its name differs, it has another provider config, its allowed_models differ from those three or contain "*", or it lacks the readiness dependency
- r2: lab-auth's vault-role input is optional with an empty default, and the login step carries an if that runs it only when vault-role is non-empty; every other step runs unconditionally
  Fails when: vault-role is still required, its default is not empty, the login step has no such condition, or the tailscale join or identity step is made conditional
- r3 (judgment): after apply, a chat completion through https://bifrost.lab.orangecluster.nl/v1 with the kmctl-ci key answers for each of the three models and is refused for a fourth model such as gpt-oss:120b
  Fails when: any of the three models is refused, or the fourth answers
