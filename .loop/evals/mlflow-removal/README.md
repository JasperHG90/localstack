---
type: eval
title: 'Eval: mlflow-removal'
description: 'Definition of done for mlflow-removal: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:25:49+00:00'
slug: mlflow-removal
signoff:
  signer: delegated:jasperginn@gmail.com/coordinator
  hash: 93f0b54115bcba95127a8f9beb8fe8bbf84cdc798d119953812c8af3253b0f7e
  at: '2026-12-08T15:25:49+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: no file under deployments/, cli/, scripts/, applications/ or docs/ names mlflow, apart from the history comments in the two oauth2-proxy jobspecs, and applications/mlflow/ and scripts/mlflow_gateway_endpoint.sh are gone
  Fails when: a case-insensitive git grep for mlflow over tracked files under those folders, excluding oauth2-proxy.hcl and oauth2-proxy-registry-ui.hcl, finds a match, or either path still exists
- r6: the kmctl-knowledge-audit entry stays in vault_ci_callers with its repository, any_ref, environment and workflow, and no mlflow_user
  Fails when: the entry is gone, any of those four fields changed, or it still carries mlflow_user
- r2: the mlflow bucket is gone from the bucket list, the durable buckets, backup-s3 and restore-s3, and the backup coverage tests agree
  Fails when: any of those still names mlflow, or the bucket and backup tests fail
- r3: the C4 diagrams and the knowledge bundle match the cluster without MLflow, and a draft decision record supersedes ADR 0037, 0038 and 0040
  Fails when: the C4 test fails, kmctl check fails, or no draft record supersedes those three ADRs
- r4: repo hooks, the CLI suite and the dash tile tests pass
  Fails when: just pre_commit, the CLI suite or the dash backend tile tests fail
- r5 (judgment): after applying the infrastructure root and then the applications root, terraform plan in both roots shows no changes and names no mlflow resource, the mlflow and mlflow_auth databases and the mlflow bucket no longer exist, no default/mlflow/ KV path remains, mlflow.lab.orangecluster.nl no longer routes to a backend, and orangepi4a shows MLflow's 1536 MB unallocated again
  Fails when: either plan shows changes or an mlflow resource, a database, the bucket or a KV path remains, the hostname still reaches MLflow, or orangepi4a's unallocated memory did not rise by about 1536 MB
