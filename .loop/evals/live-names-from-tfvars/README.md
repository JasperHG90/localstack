---
type: eval
title: 'Eval: live-names-from-tfvars'
description: 'Definition of done for live-names-from-tfvars: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T10:32:07+00:00'
slug: live-names-from-tfvars
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 63891ecbe868bc74133358e27bc6956ec024c70cb686e5360b9f16ccdf647b68
  at: '2026-12-02T10:32:07+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: both roots format and validate, and the repo hooks and CLI suite pass
  Fails when: just pre_commit or the CLI suite fails
- r2 (judgment): no tracked file names the live provider key suffix or the two excluded key names; the Grafana files hold the placeholder and the Bifrost config builds the key, env var and Vault path from the variable
  Fails when: a tracked file outside .loop/ holds a scrubbed name, the placeholder is missing, or bifrost.hcl or services.tf hard-code the key name
- r3 (judgment): terraform plan in the applications and infrastructure roots, with the operator's prod.tfvars, shows no change to nomad_job.bifrost or the Grafana job; only the always-run firewall replacements and changes from other landed tickets appear
  Fails when: either plan updates nomad_job.bifrost or the Grafana job
