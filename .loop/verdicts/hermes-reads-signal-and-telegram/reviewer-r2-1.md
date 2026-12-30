---
type: verdict
title: 'Verdict: hermes-reads-signal-and-telegram reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-reads-signal-and-telegram: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T21:44:59+00:00'
slug: hermes-reads-signal-and-telegram
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. I found no other id that reaches the global search or the chat with sign-in codes, and an ordinary chat still reads.

## Checked

- Gates: my own `gate_stamp` run on this tree is green: pre_commit, cli_tests and r1 to r8.
- Code: I read `telegram_read` and the Telegram tests again. r6's test now covers 0, "0", an id that resolves to 777000 and a stray message.
- Real Telethon 1.46.0, with only its network calls replaced. I made the replies hostile: both of Telethon's caches knew 777000, the server resolved every unknown user id to it, and each history reply held a message from it. I tried 26 inputs: 0 in several forms, fractions, booleans, text and non-Latin digits, 777000 with each chat and channel prefix, ids that wrap at 32 and 64 bits, a phone number, `me` and nothing. None returned the code, and none sent a global search.
- An ordinary private chat and an ordinary group id still return their message.
- The `server.py` installed on the Mac has the same SHA-256 as the one in this tree.

Not checked: Telegram's real servers, because nobody has signed in yet.

## Findings

- **f1**: resolved. `telegram_read` refuses 0 before it connects, resolves the id with `get_input_entity`, refuses when the peer is user 777000, and gives `get_messages` the peer, never a bare id. It also drops any message whose `chat_id` is 777000. With both caches filled, -1000000777000 does resolve to that chat inside Telethon, and the new check on the peer is what refuses it.

## Notes

- Not asked for: an id beyond 64 bits ends in a raw `OverflowError`. It returns nothing from any chat.
