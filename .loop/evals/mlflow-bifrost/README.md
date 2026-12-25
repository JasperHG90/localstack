---
type: eval
title: 'Eval: mlflow-bifrost'
description: 'Definition of done for mlflow-bifrost: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T12:18:58+00:00'
slug: mlflow-bifrost
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 8b3a017c9f59abd59e0b2f05c9456bcddf79a96ab1200c6bb33953afefde6cef
  at: '2026-11-30T12:18:58+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Terraform declares bifrost_virtual_key.mlflow allowing only the ollama provider, writes its value to Vault KV under default/mlflow/, the MLflow jobspec templates it as OPENAI_API_KEY from Vault with OPENAI_BASE_URL at Bifrost's /v1, and bifrost.hcl routes the mlflow key's gpt-5-mini to ollama deepseek-v4.1-flash at priority 9, between the hand-made rules at 0-3 and the passthrough at 10
  Fails when: the mlflow virtual key names any provider other than ollama, its value is not written to Vault under default/mlflow/, the jobspec puts the key in a literal or the env block or omits OPENAI_BASE_URL, the routing rule is missing, matches another key or model, targets anything but ollama/deepseek-v4.1-flash, or has a priority outside 4 to 9
- r2: both roots format and validate and the repo hooks pass
  Fails when: just pre_commit exits nonzero
- r3: the CLI suite passes
  Fails when: any test in cli/tests fails
- r4: the knowledge bundle and docs stay consistent
  Fails when: kmctl check reports an error
- r5 (judgment): after applying the applications root, the plan before apply adds only the virtual key and its KV write and updates nomad_job.mlflow and nomad_job.bifrost in place, replaces null_resource.bifrost_ready (beside the always-run firewall rules); afterwards a judge on openai:/ollama/deepseek-v4.1-flash and a Detect Issues run on gpt-5-mini both return results and Bifrost logs both under the mlflow key on ollama
  Fails when: the plan lists any other change or destroy, Bifrost does not come back healthy after the restart, either run fails, or Bifrost logs either call under another key or provider
