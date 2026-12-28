---
type: verdict
title: 'Verdict: maintainer-reports-to-hermes reviewer round 2'
description: 'reviewer verdict for round 2 of maintainer-reports-to-hermes: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-28T10:30:38+00:00'
slug: maintainer-reports-to-hermes
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1, f2 and f3 are fixed, and nothing a model or an error wrote can reach the new lines. One rare case is left, f4: the report can list an item as filed and also as refused. It is optional hardening and does not hold up the commit.

## Checked

- **Gates.** `gate_stamp` ran on this tree, fingerprint `7c5f9779`: green, with both gates and rows r1 to r8 and r10 passing.
- **Titles and errors in the report.** `answer` prints `what` for all three lists and `address` for filed items only. `what` is built from fixed words, a component name from `components.yaml` and checked versions. `title` is only compared. The error goes back to the model and is not kept.
- **Tests against broken code.** In a scratch copy I made the report print the title, print the error, merge items by their words, and keep a refused item after it was filed. `TestTheReportNamesWhatFoundNoRoom` or `TestTheReportNamesWhatGitHubDidNotTake` failed each time.
- **Filed and refused at once.** I drove three cases with a scratch test. They are under f4. The common case, refused and then filed on a retry under the same title, comes out right.
- **f3.** Read the comment in `report.go`: what is left is true.

## Findings

- **f1**: resolved in `spend` and `add` in `maintainer.go`, and in README lines 284 and 285.
- **f2**: resolved in `record` in `maintainer.go`, `errProposed` in `repo.go` and the lists in `task.go`.
- **f3**: resolved in `newReporter` in `report.go`.
- **f4** (not blocking): three cases gave a wrong report. First, an update was filed, the model asked for it again, and the lookup of pull requests failed: the item is under "Items filed" and "GitHub did not take". Second, the same repeat after the limit: it is under "Items filed" and "Found, but over the limit". Third, GitHub made the pull request but the answer was lost, and the retry got "already proposed": the item stays under "GitHub did not take" although it exists. Suggested fix: skip `add` when the title is already in `filed`, and drop the title from `failed` on `errProposed`. For issues, the "already filed" check in `fileIssue` returns before `record`, so the third case needs the same step there. It can wait because each case needs a repeated call plus a network fault or a full budget, and the filed line with its link is still right in the first two.

## Notes

When the model rewords the title on its second try, both tries are listed, the first as refused and the second as filed. This is not blocking and asks for nothing: both lines are true, since GitHub did refuse the first try, and code cannot tell that two titles mean the same item.
