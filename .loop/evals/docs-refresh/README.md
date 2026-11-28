---
type: eval
title: 'Eval: docs-refresh'
description: 'Definition of done for docs-refresh: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-28T09:41:31+00:00'
slug: docs-refresh
signoff:
  signer: delegated:jasperginn@gmail.com/orchestrator
  hash: 1abcdafdb57ff441be5ba38c340b805a2a1cfc827ad3616cfb85446fa3a189fc
  at: '2026-11-28T09:41:31+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: every recipe in deployments/infrastructure/justfile and deployments/applications/justfile that runs localstack env is a shebang recipe, so its terraform lines see the exported tokens
  Fails when: a recipe body contains localstack env and its first body line is not a #! line
- r2: .devcontainer/.env.example sets none of VAULT_TOKEN, NOMAD_TOKEN or CONSUL_HTTP_TOKEN
  Fails when: an uncommented line in the example assigns any of the three variables
- r3: while nomad_job.memex is commented out, haproxy.hcl has no memex acl, use_backend or backend, alert-rules.yaml has no rule on task memex, the Grafana services and cluster-overview dashboards have no memex panel or regex, and no firewall rule admits 192.168.2.46 to hermes port 8642
  Fails when: nomad_job.memex is absent and haproxy.hcl, alert-rules.yaml, services.json or cluster-overview.json names memex outside a comment, or local.firewall_rules admits .46 to 8642
- r4: the two finished one-shot how-to pages are gone, roll-out-vault-login-mfa.md stays, and no tracked file outside decision records, handoffs, the bundle log and .loop links to the deleted ones
  Fails when: carry-the-kept-trees-over-to-the-new-openviking.md or connect-claude-code-to-openviking.md exists, roll-out-vault-login-mfa.md is missing, or git grep finds either deleted filename outside those exclusions
- r5: a how-to for installing the localstack CLI exists, every how-to passes the skeleton check, and the knowledge bundle and doc indexes are consistent
  Fails when: the install page is missing, a how-to fails test_how_to_skeleton, or kmctl check fails
- r6: the stale architecture PNGs are gone and .okf/architecture/cluster-c4.md holds C4 System Context and Container diagrams in Mermaid, each with a title and only Mermaid C4 element macros
  Fails when: docs/reference/architecture/ still exists, the page lacks a C4Context or C4Container block, a block has no title line, or a block uses a macro outside Mermaid's C4 set
- r7: every Nomad job resource in both Terraform roots appears as a container in one of the C4 Container diagrams in cluster-c4.md (split by subsystem to stay readable), and no diagram shows memex as running
  Fails when: a nomad_job resource name has no matching container in any C4Container block, or a C4Container block has a memex container
- r8 (judgment): README.md and docs/ pages no longer make the claims the 2026-11-28 audits found the code contradicts: memex as running, Hermes as the gateway, a pytest pre-commit hook, the CONSUL_TOKEN bridge, missing ov-sync workloads and roles, and drifted counts
  Fails when: a reviewer re-checking the audit findings finds a claim still contradicted by the code
- r9 (judgment): every Mermaid block in cluster-c4.md is valid Mermaid C4 syntax
  Fails when: a reviewer reading each block against the c4-diagrams skill's mermaid-c4 syntax reference finds wrong macro argument order, an unquoted comma in a label, or an undefined alias in a Rel; mermaid-cli cannot be fetched in this environment, so the operator's GitHub render is the final check
