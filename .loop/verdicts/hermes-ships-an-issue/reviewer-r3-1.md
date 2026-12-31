---
type: verdict
title: 'Verdict: hermes-ships-an-issue reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-ships-an-issue: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T22:33:48+00:00'
slug: hermes-ships-an-issue
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

f6 is fixed, and nothing blocks. One optional hardening is left (f7).

## Checked

- `gate_stamp`: green, fingerprint 61851f98049b, both gates and r1 to r14.
- Read `tell()`, `send_messages()` and the new test. The test inserts a second message while the first is being sent and raises `http.client.IncompleteRead`. It would fail on the round 2 code for both reasons: the error type and the taken id.
- f1, f2, f3 and f5 were not sent back. I did not read them again; their tests pass in this stamp.
- No checklist lines were printed.

## Findings

- **f1**, **f2**, **f3** and **f5** were resolved in round 2.
- **f6** resolved in `send_messages()`.
- **f7** (hardening, not blocking), found by reading and not reproduced. In round 2 I offered two fixes as equal, and they are not: putting the text back without an id leaves the reuse of ids itself. If thread B has read its list, thread A sends that row, and a new message then gets the freed id, B deletes the new message and sends the old one twice. It needs two threads sending at once and a new message in that short gap. `id INTEGER PRIMARY KEY AUTOINCREMENT` closes it.

## Notes

- A stop of the gateway between the delete and the send still loses that message. That is the price of never sending twice.
