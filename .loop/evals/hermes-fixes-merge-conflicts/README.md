---
type: eval
title: 'Eval: hermes-fixes-merge-conflicts'
description: 'Definition of done for hermes-fixes-merge-conflicts: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T18:58:11+00:00'
slug: hermes-fixes-merge-conflicts
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 26e8bfef930763b9c74ff5c8c18393e02cf00f47987e199d563b9c25757fbee6
  at: '2027-01-01T18:58:11+00:00'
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
- r5: Each new comment, line comment and review of the operator on Hermes's pull request gets the reaction eyes at the next look, also while a run is busy, and nobody else's does.
  Fails when: The builder writes this test, parametrized over a comment, a line comment and a review, each written once while the pull request is idle and once while a run is busy. It fails when one look after the operator wrote it, the made-up GitHub does not have exactly one reaction eyes on that item, when a later look asks for the reaction again, when an item of a stranger, a bot or Hermes gets a reaction, when the item written during a run starts a second run before that run ends, or when the first look after that run ends does not start exactly one run with the item's text in its task. The made-up GitHub must refuse a REST reaction on a review, because GitHub's REST API has none: there the reaction counts only through the GraphQL mutation addReaction with the review's node_id.
- r6: When GitHub refuses the reaction, Hermes still works on the operator's comment.
  Fails when: The builder writes this test, with a made-up GitHub that answers each reaction with an error. It fails when no reaction was asked for, when nothing about the refusal is logged, or when the looks after the operator's comment do not give exactly one start with the comment's text in its task.
