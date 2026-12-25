---
type: eval
title: 'Eval: live-names-from-tfvars'
description: 'Definition of done for live-names-from-tfvars: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T10:37:50+00:00'
slug: live-names-from-tfvars
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 086dc02f27c399883901b013782f31008264ad0c7b51996ad3701746c5f08abc
  at: '2026-12-02T10:37:50+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: both roots format and validate, and the repo hooks and CLI suite pass
  Fails when: just pre_commit or the CLI suite fails
- r2 (judgment): the Bifrost config and services.tf match their pre-scrub text exactly (the operator keeps the provider key's name public); no tracked file names the two client keys the Grafana rule skips, the Grafana files hold the placeholder, and the rendered files match their pre-scrub text
  Fails when: bifrost.hcl or the applications services.tf differs from its pre-scrub text, a tracked file outside .loop/ names a client key, or a rendered Grafana file differs from its pre-scrub text
- r3 (judgment): terraform plan in the applications and infrastructure roots, with the operator's prod.tfvars, shows no change to nomad_job.bifrost or the Grafana job; only the always-run firewall replacements and changes from other landed tickets appear
  Fails when: either plan updates nomad_job.bifrost or the Grafana job
