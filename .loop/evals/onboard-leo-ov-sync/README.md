---
type: eval
title: 'Eval: onboard-leo-ov-sync'
description: 'Definition of done for onboard-leo-ov-sync: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:27:24+00:00'
slug: onboard-leo-ov-sync
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: fc3c998e7fa92a71058b0347e526e3dafc7f46014f786785a57e8f9ceb567091
  at: '2026-12-05T19:27:24+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: vault_ci_callers holds leo-openviking-sync for JasperHG90/Leo, refs/heads/main, environment lab, workflow openviking-sync.yaml, ov_sync true, and the ov-sync prefixes map JasperHG90/Leo/ to viking://user/jasper/resources/projects/leo/
  Fails when: test_default_callers or test_ov_sync_prefix_map fails, or either list lacks the Leo entry
- r2 (judgment): both roots were applied from saved plans that held only the resources onboard-repo allows, and vault read auth/jwt-github/role/leo-openviking-sync shows bound claims for JasperHG90/Leo, refs/heads/main, lab and the openviking-sync.yaml workflow_ref
  Fails when: the role is missing or binds other claims, a plan held an unlisted change, or the apps root was not applied
- r3 (judgment): no other caller, prefix or test entry changes
  Fails when: the diff touches any vault_ci_callers entry, prefix or expected test entry other than the new Leo ones
