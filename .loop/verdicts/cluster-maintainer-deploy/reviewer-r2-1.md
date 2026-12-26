---
type: verdict
title: 'Verdict: cluster-maintainer-deploy reviewer round 2'
description: 'reviewer verdict for round 2 of cluster-maintainer-deploy: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-26T23:28:04+00:00'
slug: cluster-maintainer-deploy
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three round 1 findings are fixed, and I found nothing the fixes broke.

## Checked

- **Code.** I read the whole playbook and the whole test file, but not a diff between the two round trees.
- **Gates.** I read the stamp file for 201d4b8d, the newest one for this ticket: green for pre_commit, cli_tests, r1 to r4 and r8. I did not run the gates again and had no gate_verify tool to confirm that the stamp matches the worktree.
- **Tests.** In a scratch copy of the staged tree, test_cluster_maintainer.py gives 19 passed, none skipped. Three mutants there each fail exactly the new test meant for them: every gateway name given one id, every callers line given one id, and the maintainer's proxy left out of the removal.
- **Board, read only.** Four containers are up, all created at 23:26 UTC, and none belongs to the maintainer. Its folder is gone. The other two folders hold only their own files, mode 0640. The compose files have this tree's checksums, and both sockets are active.
- **Docs.** The node page, the app's README and the deploy how-to still agree with the playbook.

## Findings

- **f1**: resolved. The removal runs after the Vault read and only when the token is missing. A Vault failure other than "No value found" still stops the play, so an outage does not remove the maintainer. Folders are made only for programs with credentials.
- **f2**: resolved. The programs are recreated on every run, so a run that stopped between the copy and the start is repaired by the next one.
- **f3**: resolved. The test takes the expressions from secrets.tf and requires five different tokens, with the gateway's equal to the programs' own.

## Notes

- Nobody has seen the removal act on a running maintainer: there has never been one on the board. The board shows only that the play gets past those tasks when there is nothing to remove.
- The recap (ok=15 changed=2 failed=0) is the implementer's report. The container times and the missing folder fit it.
