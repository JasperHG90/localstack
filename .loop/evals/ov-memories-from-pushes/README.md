---
type: eval
title: 'Eval: ov-memories-from-pushes'
description: 'Definition of done for ov-memories-from-pushes: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:43:02+00:00'
slug: ov-memories-from-pushes
signoff:
  signer: delegated:jasperginn@gmail.com/main
  hash: e4878a80eb982c91a1d73fa14c98f84cb4df20638b7bfb78973b83ee35f32aa3
  at: '2026-12-14T12:43:02+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: with its manifest input on, sync.py writes <owner>/<repo>/_state/pushes/<sha>.json after its uploads and deletes, holding repo, sha, commit subject, and the added, changed and deleted .okf/**/*.md files, each changed file with a unified diff of the old bucket object against the new file
  Fails when: no manifest is written, it is written before an upload or delete, a field is missing, a file outside .okf/ or a non-Markdown file (.drawio, .png, a script) is listed, or a changed file's diff is not the difflib unified diff of the old object against the new text
- r2: sync.py writes no push manifest when the input is off, when no .okf/ file changed, or for a change that touches only generated index.md files, and never lists an index.md
  Fails when: a manifest is written in any of those cases, or an index.md appears in one
- r3: the consumer turns one push manifest into sessions of at most 70 KB of message text (a single larger message alone), each with memory_policy self enabled, peer disabled, memory_types ["entities"] and working memory disabled, one message per file (the diff for a changed file, the whole text for an added one, a deleted-file message for a delete) each citing the file's viking:// URI, a first message with the neutral framing and the one link-keeping line, then a commit
  Fails when: the fake OpenViking sees a session over 70 KB holding more than one file message, a file message split across sessions, a different memory_policy, a file without its own message, a message without its URI, any other instruction text, or a session without a commit
- r4: a redelivered manifest event, or a restart after a chunk's session was created but before its commit, opens no second session for that chunk attempt, and a chunk whose extraction task fails is sent again as a new attempt with a new session id
  Fails when: the fake OpenViking sees two session creates for one chunk attempt, or a chunk whose task failed is never sent again
- r5: catch-up sends a push manifest whose event was lost, and a failed send retries with the record's pending backoff
  Fails when: a manifest with no settled record entry is never sent by catch-up, or a failed send is not retried
- r6: file events keep being delivered while a push session is slow or failing
  Fails when: a file event waits for a push send to finish, or the push path takes more than one OpenViking request slot
- r7: the existing ov-sync-consumer and openviking-sync tests still pass
  Fails when: any Go test in the consumer or any test in test_openviking_sync_action.py fails
- r8 (judgment): after a live push to main that changes an .okf/ Markdown file, OpenViking holds one committed session per chunk of that push's manifest (one for a small push) whose extraction task completed, entity memories linked to the changed file's URI appear in jasper's memory tree, and the file sync's log lines for that push are not delayed
  Fails when: a chunk has no completed session or more than one completed session, no memory cites the changed file's URI, or the file sync logs arrive later than the push session's
- r9 (judgment): a draft decision record partly reverses ADR 0020 (memories come from repo pushes, agent sessions stay uncaptured, churn of reworded entity cards accepted), ADR 0020 gets a dated Corrections line, and the consumer page, data diagram and summary describe the push path
  Fails when: the record is missing or not a draft, ADR 0020's body is rewritten, or a page still says nothing writes memories automatically
- r10: the knowledge bundle's indexes and links stay valid after the record and page edits
  Fails when: kmctl check reports an error
