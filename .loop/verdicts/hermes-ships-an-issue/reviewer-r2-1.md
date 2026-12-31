---
type: verdict
title: 'Verdict: hermes-ships-an-issue reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-ships-an-issue: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T22:19:23+00:00'
slug: hermes-ships-an-issue
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The four fixes hold. The new message table has one narrow way to lose a message (f6). The fix is one line, so it need not come back.

## Checked

- `gate_stamp`: green, fingerprint 6dea2d6e6993, both gates and r1 to r14.
- Read `github_ship.py` from `tell()` on, the new table in `github_triage.py`, the new tests, and the changed lines of the how-to and ADR 0088.
- f1: `test_a_run_without_an_answer_is_told` covers a comment and a failed check, and that a new comment starts a run again. Telling without a retry is a fair choice, and the how-to says it.
- f2: the test tries both orders of push and pull request. A second test shows that a newer run for the same event still replaces the old one.
- f3: the test holds a message through an outage and a reload, and it goes out once.
- One probe in a throwaway copy, now deleted: a second `tell()` while the first message is being sent and Telegram is down. A message was lost.
- No checklist lines were printed.

## Findings

- **f1** resolved in `finish()`.
- **f2** resolved in `finished_checks()`.
- **f3** resolved by `tell()` and `send_messages()`.
- **f5** resolved in ADR 0088 and step 5 of the how-to.
- **f6** (bug, not blocking). `messages.id` is `INTEGER PRIMARY KEY` without `AUTOINCREMENT`, so SQLite reuses the highest id once its row is deleted. The look's thread and the end of a run can both tell. If the second inserts while the first waits for Telegram, the first cannot go back under its id. The error is no OSError, so it also ends that look early. Use `AUTOINCREMENT`, or put the text back without an id. Not blocking: it needs an outage and two messages within seconds.

## Notes

- `send_messages` puts a message back only after an OSError or ValueError. An `http.client.HTTPException`, such as a cut-off answer, or a stop of the gateway between the delete and the send still loses it.
