---
type: verdict
title: 'Verdict: hermes-apple-tools reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-apple-tools: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:28:45+00:00'
slug: hermes-apple-tools
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Both findings of round 2 are fixed, and the fix broke nothing it touched. The seven earlier fixes are still in the tree.

## Checked

- **Gates.** `gate_stamp hermes-apple-tools` is green on fingerprint 19fb0c70, the tree this round binds: pre_commit, cli_tests and r1 to r15.
- **html_text, by running it.** Ten small pages: an unclosed head, style and comment, a style inside a comment, a comment inside a style, Outlook's conditional comments, a stray closing tag and a bare `<`. All kept the text a reader would see.
- **Time.** Ten hostile patterns repeated 100,000 and 400,000 times. The slowest took 1.3 seconds.
- **mail_search.** Read the changed lines.
- **Earlier fixes.** Searched for the lines that fixed f1, f2 and f4 to f7. f3 is covered by the timing above.

## Findings

- **f1, f2, f3, f4, f5, f6, f7: resolved** in round 2, and still in place.
- **f8: resolved.** `html_text` drops comments first, hides script, style and title only when they close later, and no longer hides a whole head. The new test has both of my pages, an unclosed style and an unclosed comment.
- **f9: resolved.** The dead branch is gone.

## Notes

The builder reports killing the server on the Mac and seeing Hermes's own MCP code start a new one on the next call. That answers my round 2 note. I did not repeat it.

Still waiting for the operator's clicks: real calendars, a change to a real repeating event, a real draft, and WhatsApp's real database.
