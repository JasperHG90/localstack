---
type: verdict
title: 'Verdict: hermes-reads-signal-and-telegram reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-reads-signal-and-telegram: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T21:28:07+00:00'
slug: hermes-reads-signal-and-telegram
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

One blocking finding. The guard that keeps Telegram's sign-in codes away from Hermes has a hole: chat id 0 turns `telegram_read` into a search over all chats. The rest holds: file modes, read-only access, the Signal key and database, and the live record.

## Checked

- Gates: I ran `gate_stamp` on the worktree. It is green: pre_commit, cli_tests and r1 to r8.
- r1 to r8: I read each test against its `fails_when`. They assert what the rows say. r6 tries 777000, -777000 and the string form, but not 0.
- r9 (judgment): I read spike 4's output and scripts. The pinned packages are there, the second playbook run changed 0, 27 tools are listed, the four new tools each ended within two seconds in a named step, and the gateway gave the guard's refusal. It passes.
- Telethon 1.46.0: I read its source and ran the real library with only the network calls replaced. `telegram_read(777000)` is refused. `telegram_read(-1000000777000)` finds no chat. `telegram_read(0)` sends `SearchGlobalRequest` and returned an invented message from 777000. The requests a read makes neither send nor acknowledge anything. The client also builds on Python 3.14, which the Mac runs.
- Signal: `signal_chats` read a real SQLCipher database in WAL mode through `mode=ro`, with its writer still open. That run replaced `signal_key`; the test for r2 covers the unsealing. The columns the queries use appear in Signal Desktop v8.39.3's source.
- Secrets: `signal-secret` is created with 0600, the Telegram files under umask 077, and `files_*` cannot reach the folder. The Keychain is read only in the path a person starts. On the Mac, Nomad runs in the user's GUI domain, so `open` has a session to start apps in. I did not start one.

## Findings

- **f1** (blocking): `telegram_read` refuses only `abs(int(chat)) == 777000`. In Telethon's `_MessagesIter`, `if entity:` is false for 0, so `get_messages(0)` becomes `messages.searchGlobal` with an empty query over every chat. Nothing after that checks which chat a message came from. I did not test what Telegram's server answers to an empty global search; Telethon's documentation asks for a search text there, so it may return an error or nothing. The guard must not depend on that, because this chat is what keeps text that steers Hermes from signing in as the operator. Fix: refuse 0, resolve the chat first and refuse when it is user 777000, and preferably also drop any message whose `chat_id` is 777000. Add 0 to the r6 test, with a stand-in that answers 0 the way Telethon does, across all chats.

## Notes

- Not asked for: Telethon keeps a write lock on the session file from its first saved result until it disconnects. A second call that waits longer than five seconds would end in `database is locked`. I judge this rare.
- Not asked for: `need_running` ignores the exit code of `open`, so an app that cannot start still gives "It is starting now".
