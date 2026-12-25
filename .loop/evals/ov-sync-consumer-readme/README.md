---
type: eval
title: 'Eval: ov-sync-consumer-readme'
description: 'Definition of done for ov-sync-consumer-readme: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:48:33+00:00'
slug: ov-sync-consumer-readme
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: 6aef1089b62c9ab5ea8d5c589b25bbfb19484f15acb6787a97676194373e7ab0
  at: '2026-12-05T19:48:33+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: applications/ov-sync-consumer/README.md exists and holds a C4Context and a C4Container mermaid block
  Fails when: the file is missing or lacks either block
- r2 (judgment): every path, justfile recipe, NATS subject, stream, key-value bucket, port and endpoint the README names exists in the code or Terraform, and it links to .okf/components/ov-sync-consumer.md rather than repeating it
  Fails when: a named thing does not exist or differs from the code, or the README copies the component page's design detail
- r3 (judgment): both diagrams pass every item of the c4-diagrams review checklist and parse with mermaid-cli
  Fails when: a checklist item fails without a stated reason, or mermaid-cli reports a parse error
