---
type: verdict
title: 'Verdict: docs-staleness-fix reviewer round 2'
description: 'reviewer verdict for round 2 of docs-staleness-fix: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-13T19:40:41+00:00'
slug: docs-staleness-fix
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This was a narrow round, and f1 is fixed. The manifesto now names all three
SeaweedFS static-key exceptions, and each one matches the code. The stamp is
green and nothing else changed.

## Checked

- `git diff HEAD -- .okf/manifesto.md` in the worktree. The value now says
  the SeaweedFS exceptions are OpenViking's `openviking-v2` key and the static
  keys of the `backup` and `restore` users, which backup-s3 and restore-s3
  read from Vault.
- Traced each key in the code:
  - deployments/applications/secrets.tf:673-686 writes
    `aws_iam_access_key.seaweedfs_backup` and `.seaweedfs_restore` to
    `default/backup-s3/seaweedfs` and `default/restore-s3/seaweedfs`.
  - deployments/infrastructure/services.tf:894 and :908 pass those paths to
    the restore-s3 and backup-s3 jobspecs.
  - restore-s3.hcl:88-89 and backup-s3.hcl:52-53 read access_key and
    secret_key from them.
- The fix touched nothing around it. The PostgreSQL sentence and its ADR 0060
  link are unchanged.
- gate_stamp docs-staleness-fix (worktree, not cached): green. pre_commit
  exit 0, cli_tests exit 0, eval rows r1 to r15 exit 0.

## Findings

- f1: resolved at .okf/manifesto.md:104-107, which now lists all three
  exceptions. Each matches the code.

## Notes

The rewrap leaves one short line ("restore-s3 jobs read from Vault.
PostgreSQL"). It is cosmetic only.
