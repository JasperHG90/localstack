---
type: eval
title: 'Eval: mlflow-bifrost'
description: 'Definition of done for mlflow-bifrost: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T12:14:42+00:00'
slug: mlflow-bifrost
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 721109cbc4f6ac1de71daba0cf30bb9b7996bf381e070adeaa19bb20d7921323
  at: '2026-11-30T12:14:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Terraform declares bifrost_virtual_key.mlflow allowing only the ollama provider, writes its value to Vault KV under default/mlflow/, the MLflow jobspec templates it as OPENAI_API_KEY from Vault with OPENAI_BASE_URL at Bifrost's /v1, and bifrost.hcl routes the mlflow key's gpt-5-mini to ollama deepseek-v4.1-flash at a priority below the passthrough rule
  Fails when: the mlflow virtual key names any provider other than ollama, its value is not written to Vault under default/mlflow/, the jobspec puts the key in a literal or the env block or omits OPENAI_BASE_URL, the routing rule is missing, matches another key or model, targets anything but ollama/deepseek-v4.1-flash, or has a priority of 10 or more
- r2: both roots format and validate and the repo hooks pass
  Fails when: just pre_commit exits nonzero
- r3: the CLI suite passes
  Fails when: any test in cli/tests fails
- r4: the knowledge bundle and docs stay consistent
  Fails when: kmctl check reports an error
- r5 (judgment): after applying the applications root, the plan before apply adds only the virtual key and its KV write and updates nomad_job.mlflow and nomad_job.bifrost in place (beside the always-run firewall rules); afterwards a judge on openai:/ollama/deepseek-v4.1-flash and a Detect Issues run on gpt-5-mini both return results and Bifrost logs both under the mlflow key on ollama
  Fails when: the plan lists another change or a destroy, either run fails, or Bifrost logs either call under another key or provider
