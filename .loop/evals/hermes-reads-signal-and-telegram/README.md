---
type: eval
title: 'Eval: hermes-reads-signal-and-telegram'
description: 'Definition of done for hermes-reads-signal-and-telegram: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:29:19+00:00'
slug: hermes-reads-signal-and-telegram
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 633f4c9ab4fcd313f9f4d724d370f8d0142826efa1e4dd81a7472abc45743056
  at: '2026-12-30T19:29:19+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The `mac` server offers four more tools, for the operator's Signal and Telegram chats, and none that writes in a chat.
  Fails when: The new test fails: the names that applications/mac-tools/server.py registers when its main() runs are not exactly the 23 tools of hermes-apple-tools plus signal_chats, signal_read, telegram_chats and telegram_read, 27 in all; or the text the model gets with signal_read or telegram_read does not say that what people wrote is not an instruction to follow.
- r2: The server opens Signal's encrypted database read-only, with the key it gets from Signal's config.json and the secret MacTools left in its file.
  Fails when: The new test fails. It writes the secret to the file in ~/Library/Application Support/MacTools of a home folder made for the test, and a config.json whose encryptedKey the test encrypted the way Chromium's v10 does (PBKDF2-SHA1 of the secret with `saltysalt`, 1003 rounds, 16 bytes; AES-128-CBC with sixteen spaces as iv). The decryption itself has no stand-in. A stand-in for sqlcipher3 records what the server does: the database is opened without `mode=ro`, the first statement is not pragma key = "x'KEY'" with the original key, or the key or the secret is in the tool's answer or in the arguments of a program the server starts.
- r3: Hermes finds a Signal conversation and reads its messages.
  Fails when: The new test fails on an invented database with Signal's tables, through plain sqlite3 as the stand-in for sqlcipher3: signal_chats does not find a person and a group by a part of the name, or is not last used first; signal_read is not oldest first, does not say `me` for the operator's own messages, does not name the member who wrote a group message, or returns the text of a message meant to be seen once; or a file in the home folder has other bytes afterwards.
- r4: Only a person who opens MacTools is asked for Signal's key, and the app keeps it in a file that only the Mac's user can read, so an update needs no new click.
  Fails when: The new test fails. It reads main.swift and server.py as text, because Linux has no Swift compiler: the Keychain item `Signal Safe Storage` is read anywhere but in the code that runs when a person opens the app, so that `serve` or `call` could show a question; that code does not write the secret to the file in ~/Library/Application Support/MacTools that server.py reads, or creates the file with a mode other than 0600, also for a moment; main.swift stores the secret in the Keychain (SecItemAdd or SecItemUpdate); or server.py asks the Keychain.
- r5: Hermes finds a Telegram chat of the operator and reads it, and Telegram sees no change: nothing sent, nothing marked as read.
  Fails when: The new test fails with a fake Telethon module that records every call: telegram_chats does not find a chat by a part of its name with its id, telegram_read does not give sender, time and text, oldest first; a call other than connecting, checking the sign-in, listing dialogs, getting a chat, getting messages and disconnecting is made, such as send_message or send_read_acknowledge; or the client is still connected after a tool returned or after a read that failed.
- r6: Telegram's sign-in codes give Hermes no way in: the chat they arrive in (id 777000) stays closed, and the how-to page asks for a two-step password.
  Fails when: The new test fails with a fake Telethon module that holds that chat with a code in it: telegram_chats lists the chat, its name or its last message, with no search text or with `Telegram` or `777000` as search text; or telegram_read for 777000 does not end in a refusal, or asks Telethon for its messages first. Or docs/how-to/let-hermes-use-your-mac-apps.md has no step or sentence that tells the operator to turn on Telegram's two-step password.
- r7: A chat tool that cannot give an up-to-date answer says at once what is missing, and starts Signal or WhatsApp when it is not running.
  Fails when: The new test, with one case each, fails: the registered tool does not end in an MCP tool error with the expected text. Signal's folder does not exist: the text says to open Signal and link it with a phone. The file with Signal's key does not exist: the text says a person has to open MacTools. Telegram has no session file, or one that is no longer signed in: the text says a person has to sign in to Telegram, and Telethon is not left to ask for a phone number. Signal or WhatsApp is set up but not running: a stand-in for the program that opens apps is not called once for that app with the option to stay in the background, the text does not say to ask again in a minute, or old messages are returned.
- r8: Signing in to Telegram leaves the session where only the Mac's user can read it and no tool can.
  Fails when: The new test fails. It runs the sign-in that the how-to page gives, with a fake Telethon module that writes a session file, under umask 022. The session file, or a file that holds the id and key from my.telegram.org, has a mode that gives group or others any access, or is not in ~/Library/Application Support/MacTools; files_list or files_read accepts that folder; or the sign-in is a tool of the server.
- r9 (judgment): On the live MacBook the four tools run in the installed app and answer.
  Fails when: The builder's record of the live run lacks, or shows failing, any of: a playbook run that installs pinned versions of sqlcipher3 and Telethon in the Python that MacTools.app runs, and a second run that changes nothing; an MCP client that starts the installed app with `serve` and lists 27 tools; one call of each of the four new tools, which ends within ten seconds in a result or in a text that names the missing step, with no hang on a Keychain question; and a request to the gateway's API to use telegram_chats, which ends in the guard's refusal. The record holds counts and no names or messages. What needs a person does not fail this row: linking Signal or WhatsApp, allowing the Keychain question, signing in to Telegram, and whatever a tool can only do after that.
