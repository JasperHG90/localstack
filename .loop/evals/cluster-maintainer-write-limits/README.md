---
type: eval
title: 'Eval: cluster-maintainer-write-limits'
description: 'Definition of done for cluster-maintainer-write-limits: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-25T21:52:46+00:00'
slug: cluster-maintainer-write-limits
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: a072665a3613dcc8c4397a427e99f5e3bf8cfeb36d3e044018fbc413087acd7e
  at: '2026-12-25T21:52:46+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: open_change_pr accepts only Markdown files under docs/, and refuses every other path with an error that says to file an issue
  Fails when: the new test in maintainer_test.go finds a docs/ Markdown file refused; or finds one of these accepted, refused without 'file an issue' in the error, or followed by a write to GitHub: alloy.hcl, nats.hcl, node-exporter.hcl, prometheus.hcl or restore-s3.hcl in deployments/infrastructure/services/, deployments/applications/database.tf, deployments/infrastructure/storage.tf, deployments/applications/services/agentgateway/gateway.yaml, a record under .okf/decisions/, a script under applications/, a Markdown file outside docs/, a file under docs/ that is not Markdown, or a refused path beside an allowed one
- r2: when a branch exists without a pull request, the next try leaves that branch alone and opens the draft pull request from the same name with -2
  Fails when: in the new test in maintainer_test.go, the fake GitHub fails the first POST to /pulls and then lists no pull request for the branch in any state, and the second try returns an error or opens no draft pull request with the -2 branch as its head; or the leftover branch no longer points at its first commit, or any PATCH, PUT or DELETE request reaches the fake
- r3: when the branch name, or the same name with -2 or -3, already has a pull request, open, closed or merged, the maintainer refuses before it makes any branch, also when the branches are deleted
  Fails when: in the new test in maintainer_test.go, for a pull request that is open, closed or merged, opened from the first name, from -2 or from -3, each with the branches present and with the first branch and the pull request's branch deleted, or when the lookup of pull requests fails for any of the three names, the call returns no error, or creates, moves or deletes any branch, or posts to /pulls; or a lookup does not ask for state=all and head=OWNER:BRANCH
- r4: the maintainer checks the -2 and -3 names the same way as the first, and refuses after -3
  Fails when: in the new test in maintainer_test.go, with the first name and -2 left over without pull requests the draft pull request is not opened from -3; or with all three left over, or with the first name left over and a closed pull request on -2, the call returns no error, creates a branch or posts to /pulls; or in any case an existing branch is moved, overwritten or deleted
- r5: list_work gives a merged pull request the state merged, and one closed without a merge the state closed
  Fails when: in the new test in maintainer_test.go, a closed pull request with pull_request.merged_at set is listed with a state other than merged, or one with merged_at null with a state other than closed
- r6: the maintainer's prompt says that merged work is done, and that closed work was turned down
  Fails when: in the new test in maintainer_test.go, the instruction constant has no sentence that holds both the words merged and done, or no sentence that holds both closed and turned down
- r7: file_issue refuses a title that was already filed, however many pages back it is
  Fails when: in the new test in maintainer_test.go, the fake GitHub serves 250 items in pages of at most 100 and file_issue accepts a title found only on the third page, or writes to GitHub
- r8: the repository's gates pass
  Fails when: pre-commit, which runs gofmt, go vet and all Go tests of the module, the CLI tests or kmctl check fails
