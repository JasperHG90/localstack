---
type: eval
title: 'Eval: mlflow-to-openobserve'
description: 'Definition of done for mlflow-to-openobserve: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:02:49+00:00'
slug: mlflow-to-openobserve
signoff:
  signer: delegated:jasperginn@gmail.com/coordinator
  hash: 1cbfe64441f5f42a1b576626991677634d049aad5d26a2dd4880502b5ad8cf71
  at: '2026-12-08T15:02:49+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the openobserve jobspec runs openobserve/openobserve:v1.2.0 on orangepi4a in local mode with S3 storage, sets ZO_COMPACT_DATA_RETENTION_DAYS, mounts a host volume for ZO_DATA_DIR, reads its SeaweedFS credentials only through AWS_WEB_IDENTITY_TOKEN_FILE, AWS_ROLE_ARN and an https AWS_ENDPOINT_URL_STS, and its SeaweedFS role trusts only its own job
  Fails when: the image tag differs, the node constraint is not orangepi4a, retention is unset, ZO_S3_ACCESS_KEY or ZO_S3_SECRET_KEY is set to anything, the STS endpoint is not https, the host volume and its node constraint disagree, or the role in local.seaweedfs_iam trusts another job
- r2: OpenObserve's UI host routes through its own oauth2-proxy with Vault sign-in, and the guard script and HAProxy tests cover it
  Fails when: HAProxy sends the UI host straight to OpenObserve, the guard script does not cover the new oauth2-proxy jobspec, or the HAProxy tests fail
- r3: the root password is a random_password written to Vault KV and rendered from Vault into the job, never a literal
  Fails when: ZO_ROOT_USER_PASSWORD appears as a literal in any jobspec or .tf file, or is not read from Vault in the template
- r4: the knowledge bundle, C4 diagrams and the new how-to describe OpenObserve, and repo hooks, the CLI suite and the dash tile tests pass
  Fails when: kmctl check, the C4 test, the how-to skeleton test, just pre_commit, the CLI suite or the dash tile tests fail
- r5 (judgment): after both applies: an unauthenticated browser request to the OpenObserve host redirects to Vault sign-in; after sign-in and OpenObserve's login, an OTLP span with gen_ai attributes posted to OpenObserve shows in its UI and LLM Insights; OpenObserve's data objects appear in its SeaweedFS bucket; the alloc's memory stays below its reservation for 24 hours; and the build records reservation and measured memory beside MLflow's 1536 MB
  Fails when: the host serves OpenObserve without Vault sign-in, the span is missing, the bucket stays empty, the alloc OOMs or sits at its cap, or the memory figures are not recorded
