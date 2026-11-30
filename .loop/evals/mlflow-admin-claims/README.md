---
type: eval
title: 'Eval: mlflow-admin-claims'
description: 'Definition of done for mlflow-admin-claims: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:02:15+00:00'
slug: mlflow-admin-claims
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 87aa11b6b215a248e59fbfcbb4971182f06378ee66781cf62613ea82681c5828
  at: '2026-11-30T21:02:15+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the vault provider in the rendered AUTH_PROVIDERS file has admin_source claims and the vault-workload provider does not grant admin
  Fails when: the vault provider lacks admin_source claims, or vault-workload has admin_source claims
- r2: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r3 (judgment): after apply and a fresh sign-in, the operator can add a gateway provider and sees the bifrost endpoint in the judge form
  Fails when: adding a provider is still refused or bifrost is not listed
