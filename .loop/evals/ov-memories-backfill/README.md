---
type: eval
title: 'Eval: ov-memories-backfill'
description: 'Definition of done for ov-memories-backfill: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:38:12+00:00'
slug: ov-memories-backfill
signoff:
  signer: delegated:jasperginn@gmail.com/main
  hash: 2062020211552cc9818819f7702184e5b2fc0a2054277d2b7df47535e4f18803
  at: '2026-12-14T12:38:12+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: ov-sync-consumer backfill <prefix> sends one session per top-level .okf/ folder under that prefix, whole files, each message citing its viking:// URI, with the push path's memory_policy, and leaves out generated index.md files
  Fails when: the fake OpenViking sees a session mixing folders, a diff instead of whole text, a message without its URI, another memory_policy, or an index.md
- r2: a folder too large for one session is split into sessions each estimated under the 150k-token cap, never splitting a file, and sessions are sent one after another
  Fails when: a session's estimate exceeds the cap, a file is split across sessions, or two sessions are in flight at once
- r3: backfill copies the user's memory tree to the given local folder before the first send, and sends nothing when that copy fails
  Fails when: a session is created before the backup finishes, or any session is created after a failed backup
- r4: a second backfill run for the same prefix sends no chunk already sent, and backfill never deletes a resource or memory
  Fails when: the rerun creates a session for a recorded chunk, or the fake OpenViking sees any DELETE
- r5: the existing ov-sync-consumer tests still pass
  Fails when: any Go test or go vet in the consumer fails
- r6 (judgment): the live run for JasperHG90/localstack/ leaves a backup of the memory tree as it was, one committed session per chunk, entity memories linked to .okf/ URIs from every folder, and a second run sends nothing
  Fails when: the backup is missing or incomplete, a chunk has no committed session, a folder has no linked memory, or the second run sends a session
- r7: the consumer README and component page say how to run the backfill and what it does
  Fails when: either page is silent on the subcommand, or kmctl check fails
