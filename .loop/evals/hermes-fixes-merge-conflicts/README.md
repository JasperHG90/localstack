---
type: eval
title: 'Eval: hermes-fixes-merge-conflicts'
description: 'Definition of done for hermes-fixes-merge-conflicts: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T18:54:09+00:00'
slug: hermes-fixes-merge-conflicts
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: b54ad2ee7ea8b73d5d4a85b46254fdb20d8189976f7312feb745588669abb70a
  at: '2027-01-01T18:54:09+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A merge conflict on Hermes's open pull request starts exactly one run for a commit, and a failed check or an operator's comment found in the same look goes into that same run.
  Fails when: The builder writes this test, parametrized over a conflict alone, with a failed check, and with an operator's comment. The made-up GitHub answers mergeable false on commit c1, with a base branch that is not called main. It fails when two looks give any number of starts other than 1, when a third look after that run finished, still on c1 with mergeable false, gives another start, when the task lacks the base branch's name, does not ask to merge that branch or does not say not to rebase, or when the task lacks the failed check's name or the comment's text in the cases that have one.
- r2: While GitHub answers null for mergeable, a look starts no run for a conflict and forgets nothing about earlier ones.
  Fails when: The builder writes this test, with no failed checks and no comments in it. It fails when a look with mergeable null gives a start or a Telegram message, when false after null on a new commit gives no start, when false, null, false on one commit gives a second start, or when the count of tries is lost: with null and then false on each of four commits in a row, and each run finished, there must be 3 starts and then 1 Telegram message on the fourth commit.
- r3: A conflict gets three tries in a row and then one Telegram message, and the count starts afresh once the conflict is gone or the operator comments.
  Fails when: The builder writes this test. It fails when mergeable false on four commits in a row, two looks at each, gives anything but 3 starts and 1 Telegram message, when that message lacks the pull request's link, the word stopped or the base branch's name, when a fifth commit with the conflict gives a start or a second message, when mergeable true and then false on the same commit gives no new start, or when after giving up, with mergeable true in one case and an operator's comment in another, the conflict on the next new commits does not start runs again.
- r4: The how-to on handing an issue to Hermes tells the operator that Hermes also goes on when its pull request has a merge conflict.
  Fails when: The builder writes this test. It fails when Step 5 of docs/how-to/hand-a-github-issue-to-hermes.md, with its line breaks folded, lacks the phrase merge conflict or does not say that Hermes merges the base branch into the pull request's branch.
