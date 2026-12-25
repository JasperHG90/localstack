---
type: eval
title: 'Eval: onboard-eleven-repos-vault'
description: 'Definition of done for onboard-eleven-repos-vault: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-06T12:33:31+00:00'
slug: onboard-eleven-repos-vault
signoff:
  signer: human:jasperginn@gmail.com
  hash: 43cbfff760508df50883342210dc5985deed14591df7e0385416b9f7904e827e
  at: '2026-12-06T12:33:31+00:00'
verified:
  by: human:jasperginn@gmail.com
  at: '2026-12-06T12:33:31+00:00'
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: vault_ci_callers holds <repo>-openviking-sync for each of the eleven repos (JasperHG90/<repo>, refs/heads/main, environment lab, workflow openviking-sync.yaml), with ov_sync true only for openviking_extensions, pytest-linemap, arreios, shakedown, embark, convert and data-platform-serious-game, and the ov-sync prefixes map JasperHG90/<repo>/ to viking://user/jasper/resources/projects/<repo>/ for those seven
  Fails when: test_default_callers or test_ov_sync_prefix_map fails, or either list lacks one of the new entries
- r2 (judgment): both roots were applied from saved plans that held only the resources onboard-repo allows, and vault read auth/jwt-github/role/<key> shows bound claims for each repo, refs/heads/main, lab and the openviking-sync.yaml workflow_ref for all eleven keys
  Fails when: a role is missing or binds other claims, a plan held an unlisted change, or the apps root was not applied
- r3 (judgment): no other caller, prefix or test entry changes
  Fails when: the diff touches any vault_ci_callers entry, prefix or expected test entry other than the new ones
