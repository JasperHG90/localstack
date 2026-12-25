---
type: eval
title: 'Eval: ov-sync-consumer-v0-2-2'
description: 'Definition of done for ov-sync-consumer-v0-2-2: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T15:18:44+00:00'
slug: ov-sync-consumer-v0-2-2
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: cdfea1deff8b0ea6313778eabc5c47e5d3e5fafe12af9a05507b0d9e9cc8e5e6
  at: '2026-12-02T15:18:44+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: both Terraform roots name ov-sync-consumer image v0.2.2 and no file under deployments/ names v0.2.1
  Fails when: v0.2.2 appears other than twice under deployments/, or v0.2.1 appears at all
- r2: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
- r3 (judgment): a terraform plan of each root changes only the job that carries the image: nomad_job.ov_sync_consumer in applications, nomad_job.seaweedfs in infrastructure, besides the firewall rules that replace on every run
  Fails when: either plan lists another resource to add, change or destroy
