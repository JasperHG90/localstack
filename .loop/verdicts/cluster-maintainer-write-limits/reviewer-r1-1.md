---
type: verdict
title: 'Verdict: cluster-maintainer-write-limits reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-write-limits: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T22:09:34+00:00'
slug: cluster-maintainer-write-limits
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does the four things the plan asks for, and I found nothing to fix. Free edits are limited to Markdown under docs/, a retry skips a leftover branch, merged work reads as merged, and every page of earlier work is read.

## Checked

- Gates: `gate_stamp` ran uncached and is green for both gates and rows r1 to r8, fingerprint 008530ae9559.
- Code: read the whole diff, and repo.go, maintainer.go, handler.go and api.go in full. A request that fails in `freeBranch` returns an error before any write. If GitHub opened the pull request but its answer was lost, the retry finds it and refuses.
- Rows r1 to r7: opened each test and compared it with its `fails_when`. In a scratch copy I broke the code nine ways, and a test for the matching row failed each time: the .md check, the docs/ slash, the merged sentence, state=all, paging, merged_at, the -3 pull request lookup, the third name, and the exact branch match. A tenth mutation, dropping the owner from the head query, did not compile, so for that one I only read the assertion in the fake.
- Row r8: covered by the stamp.
- Real GitHub, read only and without a token, through the changed code in dry run: branch names of merged pull requests 6, 21 and 22 were refused with the right link, two of them with a slash in the name. Pull request 22's branch is deleted, so the lookup works for a deleted branch. `Work` listed merged, closed and open items correctly. Paging against the real API was not exercised past one page, since the repository has 24 items.
- `go test -race ./...` in the scratch copy: no race. One test failed there, `TestEveryPinIsFoundInThisRepository`, only because the copy lacks the rest of the repository. It passes in the stamp.
- Consistency: README, tool descriptions, agent card, prompt and comments agree with the code. The page named in the card's example exists. ADR 0069 and 0070 say nothing that this makes false.
- Not run: `just test-local`, the Docker run against the fakes. I only read the new fake routes.

## Findings

None.

## Notes

- The prompt's "Closed means turned down" also covers issues, where closed can mean fixed. Row r6 asks for this wording, and the agent refuses to file again either way.
- A title that ends in "2" or "3" can share a branch name with a retry of the same title without the number. The result is a refusal that links the other pull request, so nothing is overwritten.
- `list_work` can now return more than the 16,000 bytes a tool result may hold, so the model may still not see the oldest items. The checks in `file_issue` and `freeBranch` do not depend on that text.
