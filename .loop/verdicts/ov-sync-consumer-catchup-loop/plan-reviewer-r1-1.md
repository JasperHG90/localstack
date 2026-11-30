---
type: verdict
title: 'Verdict: ov-sync-consumer-catchup-loop plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-sync-consumer-catchup-loop: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T21:05:48+00:00'
slug: ov-sync-consumer-catchup-loop
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: the consumer owns the folder D/name, a folder with at least one file at any depth counts as accepted, and a file-less folder counts as gone. Spike 3 backs that rule, and images already stored at D/name/name pass it without a migration. The plan breaks in six places. Routing everything that is not text to upload sends types nobody measured, and with no memory a refused one loops (p1). The same deny-list makes ordinary folders such as `.okf` look like upload folders that should be deleted (p2). Catch-up and the event path can both upload one new key (p3). A longer client timeout alone does not stop a second send while AckWait is 5 minutes and the add carries `timeout: 120` (p4). The event path's delete of an uploaded folder is unplanned and fails on 412 or the tiles ghost (p5). The 2.0 facts fold three causes into one problem and one outcome (p6).

## Checked

- Spikes 1, 2 and 3. Their READMEs cover R1 once the test is "a file at any depth" (spike 2's P4 failure is explained by spike 3). Spike 1 covers only pdf, html, csv, drawio, png and empty files.
- Code: catchup.go (decides "missing" before the lock; spares only `U/base(U)`), mapping.go (isImage is an allow-list), consumer.go (Apply on NoSuchKey does a non-recursive remove; removeIfEmpty's image branch requires an empty ls), openviking.go (add sends `timeout: 120`), main.go (150 s client, AckWait 5 m, catch-up started with Run).
- Bucket contents: the openviking-sync action uploads git-tracked files. This repo's `.okf` and `docs` hold .md, .py, .png, .drawio, .txt, .yaml, .json and a tracked `.gitignore`.
- Migration: existing images at D/name/name sit in a folder with a file, so they count as accepted and are left alone. A leftover plain file at D/name is still removed by upload() before the add. No PDFs or .html/.csv exist yet, since earlier code skipped or refused them.
- Changed files during downtime: the stream keeps events 7 days (stream.go MaxAge) and the consumer is durable, so changes replay. A change lost past that, or dead-lettered, stays stale. That matches the existing text rule ("a lost update waits for the next event") and does not break the plan.
- Spike 3 P5 (an in-flight add counted accepted early) is harmless: the add finishes even after the client drops, and nothing is left partial.
- ADR 0030 exists and is referenced only from the component page, the log and a handoff, so superseding it is ordinary.

## Findings

- p1: untested upload types plus no memory bring the loop back. Spike question: for each distinct extension under the mapped prefixes outside the content/write list (including no-extension files, dotfiles such as .gitignore, .sh, .svg, and a whitespace-only .csv), does temp_upload plus add return 200 and leave at least one file under D/name? The plan also has to say what happens to a key OpenViking refuses for good.
- p2: once routing is a deny-list, folder names cannot tell an upload folder from an ordinary directory. The plan must name the rule catch-up uses to find stale upload folders.
- p3: an event and catch-up can upload one new key twice. Check acceptance again under the key lock.
- p4: the timeout change has to account for AckWait and the server-side `timeout: 120`. Spike question: what does an add return when it outlasts `timeout`?
- p5: the event path's delete of D/name (recursive, ghost with tiles counts as gone) is neither planned nor tested.
- p6: P1 and O1 fold three causes. Split them into problems and outcomes, and consider splitting the ticket.

## Notes

Does the steady-state test guard against the bug coming back? Partly. It pins the tile and converted-file deletes and the resend of accepted keys. It does not catch p1 (the fake encodes the assumption), p2 (no dotted folder in the fixture), p3 (no concurrency) or p4. r1's text says "layouts spike 3 measured" while the plan says spike 1. Both describe the same layouts, so this is not a finding.
