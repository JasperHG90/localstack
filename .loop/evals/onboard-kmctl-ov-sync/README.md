---
type: eval
title: 'Eval: onboard-kmctl-ov-sync'
description: 'Definition of done for onboard-kmctl-ov-sync: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-05T08:21:52+00:00'
slug: onboard-kmctl-ov-sync
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: cb56318ca29027ce44f08f34ba9e9537bf3731ded12ad6318ad31e91451d6390
  at: '2026-12-05T08:21:52+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: vault_ci_callers holds kmctl-openviking-sync for JasperHG90/kmctl, refs/heads/main, environment lab, workflow openviking-sync.yaml, ov_sync true, and the ov-sync prefixes map JasperHG90/kmctl/ to viking://user/jasper/resources/projects/kmctl/
  Fails when: test_default_callers or test_ov_sync_prefix_map fails, or either list lacks the kmctl entry
- r2 (judgment): both roots were applied from saved plans that held only the resources onboard-repo allows, and vault read auth/jwt-github/role/kmctl-openviking-sync shows bound claims for JasperHG90/kmctl, refs/heads/main, lab and the openviking-sync.yaml workflow_ref
  Fails when: the role is missing or binds other claims, a plan held an unlisted change, or the apps root was not applied
- r3 (judgment): no other caller, prefix or test entry changes
  Fails when: the diff touches any vault_ci_callers entry, prefix or expected test entry other than the new kmctl ones
