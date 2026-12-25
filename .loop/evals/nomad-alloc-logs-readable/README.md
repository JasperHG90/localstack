---
type: eval
title: 'Eval: nomad-alloc-logs-readable'
description: 'Definition of done for nomad-alloc-logs-readable: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:26:08+00:00'
slug: nomad-alloc-logs-readable
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.5
  hash: 0aad19906510a16b6c47f6bb4d1bfd1204e7689d05b6f9755525018ef6ff1467
  at: '2026-12-12T19:26:08+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: nomad_acl_policy.deploy in deployments/infrastructure/machine_roles.tf grants read-logs in the default namespace, keeps submit-job, read-job, dispatch-job and the host-volume-* capabilities, and still grants none of read-fs, alloc-exec, alloc-node-exec, alloc-lifecycle, list-jobs, and no node, agent or operator block
  Fails when: read-logs is missing from the deploy policy's default namespace capabilities, a capability it already had is gone, or any of read-fs, alloc-exec, alloc-node-exec, alloc-lifecycle, list-jobs, or a node, agent or operator block appears in it
- r2: O2: .okf/components/terraform-roots.md names read-logs among what the deploy policy allows, .okf/components/gcs-backups.md and docs/reference/gcs-backups.md no longer say the deploy or operator token cannot read alloc logs, the comment above nomad_acl_policy.deploy no longer lists read-logs or dispatch-job as withheld, and kmctl check passes
  Fails when: terraform-roots.md's deploy policy bullet does not name read-logs, either gcs-backups page still says the token cannot read alloc logs, the comment still lists read-logs or dispatch-job as withheld, or kmctl check fails
- r3 (judgment): Live, after the apply: a targeted terraform plan in deployments/infrastructure changes only nomad_acl_policy.deploy (besides the known replace-every-apply firewall and terraform_data noise), and with the brokered deploy token from localstack env, nomad alloc logs -tail -n 1 exits 0 for the ov-sync-consumer, openviking and bifrost allocs on radxa-dragon-q6a and the alloy task on each other node; only exit codes and counts are recorded
  Fails when: the plan changes another Nomad ACL or job resource, or any of those alloc log reads exits nonzero
