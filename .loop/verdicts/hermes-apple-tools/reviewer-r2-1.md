---
type: verdict
title: 'Verdict: hermes-apple-tools reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-apple-tools: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:17:35+00:00'
slug: hermes-apple-tools
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All seven findings are fixed. The fix for f3 brought one small defect: a mail whose head is never closed reads as empty. That and a dead branch are plain fixes that I do not need to see again.

## Checked

- **Gates.** `gate_stamp hermes-apple-tools` is green on fingerprint c06accde, the tree this round binds: pre_commit, cli_tests and r1 to r15.
- **Code.** I read main.swift, server.py, the ADR's risks and the changed tests in the staged tree.
- **html_text.** I ran it on four small pages, see f8.
- **r16, from spike 4.** Two more builds meet the first requirement and a third run changes nothing. The 17 reading tools each answer or name what is missing, mail_read included. No server stays behind. The API request ends in the guard's refusal, and the gateway's log shows `mac` registered. The row is met.

## Findings

- **f1: resolved.** `findEvent` matches id and start, and refuses a repeating event without `occurrence`. The guest check runs on the event it found. Checked by reading; the row's test is text only and nobody has run it on a real calendar yet.
- **f2: resolved.** The formatter uses the Mac's time zone, and dates without a time stay dates.
- **f3: resolved.** The split is linear and a test times four hostile pages.
- **f4: resolved.** `need_access` runs first, and a missing file now gives its own answer.
- **f5: resolved.** A database without a `-wal` file is opened with `immutable=1`. One test covers a closed WAL database and another an open one.
- **f6: resolved.** The ADR says any program of the Mac's user can start `MacTools serve`.
- **f7: resolved.** A failed `textutil` is refused.
- **f8 (new, not blocking).** `<html><head><title>t</title><body><p>Hello</p></body></html>` gives an empty text, and so does `<!-- <style> --><p>Hello</p>`. The old pattern kept the text in both. Let `<body` end a head, skip comments, and if a hidden part never closes, keep its text. Add these two pages to the test.
- **f9 (new, not blocking).** Remove the two lines.

## Notes

When spike 4 ran, the gateway's own `mac` server process was gone (count 0, it was 2 in spike 3), and I did not find out why. Hermes 0.23.4 has code that starts a dead stdio server again when a tool is called. The guard refuses the API test before that point, so the record does not show the restart. Check it with the first call from Telegram.

Spike 4's outcome text was not written yet when I read it.
