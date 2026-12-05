---
type: verdict
title: 'Verdict: ov-sync-consumer-readme reviewer round 1'
description: 'reviewer verdict for round 1 of ov-sync-consumer-readme: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T19:57:36+00:00'
slug: ov-sync-consumer-readme
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fix. The README is accurate in almost every name, short, and links to the component page and ADRs 0026 and 0039 instead of copying them. Both diagrams pass most of the c4-diagrams checklist. Four plain fixes remain: one path in the recipe table does not exist as written, the SeaweedFS description puts the filer on port 8333, NATS is external in the Context diagram while its stream and bucket are owned containers in the Container diagram, and the two captions use the British spelling "Grey". None needs a second review.

## Checked

- Gates: I re-ran `loopctl gate stamp` in the worktree. Result: `pass gate pre_commit`, `pass gate cli_tests`, `pass eval-row r1`, `stamp green: f26a248e923ed463e625ee4db3c986c9439339b6dd855626be06e985b23e6687`.
- r1: the command greps for `^C4Context` and `^C4Container` in the file. Both lines are present and unindented. The test fails if either block is missing.
- r2 (judgment): I checked each name against the code. `receiver` and `consumer` are the subcommands in `main.go:42-44`. `127.0.0.1:20500` is the default in `main.go:56`, `RECEIVER_ADDR` in `seaweedfs.hcl:81` and the webhook endpoint in `seaweedfs.hcl:155`. Bearer check: `internal/receiver/receiver.go:100`. Msg-Id dedup: `receiver.go:110-121`. `OV_SYNC`, `ovsync.events`, `ovsync.dead` and `OV_SYNC_DELIVERED_V2` are in `internal/stream/stream.go`. KV entry fields ETag, outcome and URI: `internal/consumer/record.go:19-24`. `15m` is `CATCHUP_INTERVAL` in `ov-sync-consumer.hcl:74` and the `main.go:145` default. S3 on 8333: `seaweedfs.hcl:26` and `S3_ENDPOINT` in `ov-sync-consumer.hcl:63`. STS web identity: `main.go`. Vault token through a Nomad template: `ov-sync-consumer.hcl:43-45`. radxa: `ov-sync-consumer.hcl:16`. All seven recipes and their descriptions match the `justfile`, including the tag check in `_check-tag` between both roots' `services.tf`. The `ov-sync-consumer-go` hook is in `.pre-commit-config.yaml:85`. `nomad_job.ov_sync_consumer` and `prefixes` are at `deployments/applications/services.tf:710,724`. `vault_ci_callers` with `ov_sync` is at `deployments/infrastructure/variables.tf:135,143`. All four relative links resolve. The README links the component page and repeats none of its design detail (mapping rules, record semantics, catch-up deletes). Two misses: f1 and f2.
- r3 (judgment): I went through every item in `references/review-checklist.md` for both diagrams. Titles name the type and scope. Each diagram stays at one level and has one system in scope. The Context diagram has 7 elements and the Container diagram 7 plus a boundary. Each diagram has a caption that serves as its legend. Every element has a type macro and a description, and every container names its technology. Externals use `_Ext`, and the one Person is a human. Every relationship is a one-way `Rel` with a specific verb and a protocol, and the captions state the arrow rule (call direction), which every arrow follows. The set-consistency item fails for NATS (f3). Parse: mermaid-cli was not available (no `mmdc`, and the npx download was blocked), so nothing was rendered. I read the source against `references/mermaid-c4.md` instead. The diagram keywords and titles are on the first lines. Every macro has the argument order in the reference: Container, ContainerQueue and ContainerDb take alias, label, technology, description. Every string is quoted, including those with commas and `127.0.0.1:20500`. Aliases are unique in each diagram. The braces on `System_Boundary` balance, and `UpdateLayoutConfig` follows the reference's form. I found no parse error by reading, but the row's mermaid-cli condition has no rendered evidence.
- Plain language and slop: the file has no em dashes, no ` -- `, no prose semicolon splices, and none of the tier-1 words or spatial copulas. Lines over 80 characters are only links and table rows. The British-spelling scan hits "Grey" twice (f4).

## Findings

- f1 (docs, not blocking): the `anonymize` row says it rewrites `testdata/real_keys.txt`. The table describes recipes in this folder, but `applications/ov-sync-consumer/testdata/` does not exist. The file is `internal/consumer/testdata/real_keys.txt`. Give the full path from the module folder.
- f2 (docs, not blocking): the Container diagram's SeaweedFS description reads "Filer and S3 gateway on port 8333". Only S3 listens on 8333. The filer binds to loopback inside the container (`seaweedfs.hcl:18-19`) and sends the webhook. Something like "Filer and S3 gateway (S3 on port 8333), bucket ov-sync." fixes it.
- f3 (design, not blocking): the two levels disagree about NATS. The Context diagram draws `NATS JetStream` as a grey `System_Ext` that ov-sync-consumer "Queues events and records deliveries in". The Container diagram puts `OV_SYNC` and `OV_SYNC_DELIVERED_V2` inside the ov-sync-consumer boundary as owned containers, and its caption says the consumer owns both. So the same queue and record are external at Level 1 and owned at Level 2, which breaks the checklist's set-consistency and same-styling items. Pick one model. Either drop the NATS external system from the Context diagram, since the stream and bucket are part of the system, perhaps naming NATS in the system's description. Or make them `ContainerQueue_Ext`/`ContainerDb_Ext` outside the boundary at Level 2.
- f4 (nit, not blocking): both captions start "Grey boxes ...". `slop-scan-for-docs.md` item 8 lists "grey" for American spelling, and the target for new docs is zero. Use "Gray".

## Notes

The plan's "checked by" and row r3 ask for a mermaid-cli parse, which this environment could not run. The parse check above was done by reading. A render on GitHub after the merge, or `mmdc` where it is installed, would close that gap.
