---
type: eval
title: 'Eval: memex-removal'
description: 'Definition of done for memex-removal: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T18:43:43+00:00'
slug: memex-removal
signoff:
  signer: delegated:jasperginn@gmail.com/orchestrator
  hash: 8314c8c55ba53db599b26a313eedb00c785ec21d4c72ab09cd20c55bb50c960a
  at: '2026-11-29T18:43:43+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: no tracked file outside the allowlist (everything under .loop/, ADRs 0005, 0006, 0011, 0018, 0029, .okf/decisions/index.md, past lines in .okf/log.md, .okf/components/memex.md and its generated entry in .okf/components/index.md, the memex_oidc.tf example in .claude/rules/terraform-file-layout.md, the new decision record and its log line) mentions memex, case-insensitively, and the scan really reads the files it allows
  Fails when: any tracked file outside the allowlist contains 'memex' in any case, or the test never opens an allowlisted file, or deployments/applications/services/memex.hcl or the services/memex/ folder still exists
- r2: neither Terraform root declares a memex resource, data source, local or output, and both roots still format and validate
  Fails when: terraform fmt -check or scripts/tf_validate.sh fails, or the no-memex test finds memex in a .tf or jobspec file
- r3: the CLI suite, with test_memex_staged.py deleted and fixtures and snapshots moved to live services, passes
  Fails when: any test in cli/tests fails or test_memex_staged.py still exists
- r4: the knowledge bundle and docs indexes are consistent without the three memex how-tos, and the summary still matches
  Fails when: kmctl check reports an error, such as an index naming a deleted page or a dangling link
- r5 (judgment): after applying the applications root, then the infrastructure root, then purging the soft-deleted KV paths, the cluster holds no memex: plan in each root shows no change beyond the always-run firewall rules, Nomad lists no memex_data host volume, Vault has no secret/default/memex path or default/postgres/memex, and Bifrost lists no memex virtual key
  Fails when: either plan before apply lists anything other than the destroys and in-place updates named in the plan, either plan after apply shows a memex change, or any of those memex objects still exists
