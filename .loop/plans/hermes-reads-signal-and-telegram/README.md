---
type: plan
title: 'Plan: hermes-reads-signal-and-telegram'
description: "Hermes reads the operator's own Signal and Telegram chats on its MacBook, and cannot write in them."
slug: hermes-reads-signal-and-telegram
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-apple-tools]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:17:59+00:00'
---

# hermes-reads-signal-and-telegram

Relayed from: hermes-drives-mac-apps

## Intent

The operator asked for Telegram and Signal beside WhatsApp, which `hermes-apple-tools` reads. Hermes gets four
more tools in the same MCP server, `mac`, with the same limits: only in the operator's Telegram chat with
Hermes, and read only. No tool sends, deletes, or marks a chat as read.

**Signal.** Signal Desktop is a linked device and keeps an encrypted database on the Mac. Its key is in the
Keychain, under Signal's own name. When a person opens `MacTools.app`, it asks for that key once and writes
it to a file that only the Mac's user can read, beside the Telegram session. In the Keychain it would be tied to one
build of the app, and every update would need a person again (spike:hermes-reads-signal-and-telegram/3). So a
program that runs as the Mac's user can read Signal's database, as it can already read Messages through the app. The tools
read only that file and never show a question. The database is opened read-only. Messages meant to be seen once are left out. Signal's real database has not been opened
yet: that needs the click.

**Telegram.** Telegram's own app encrypts its data in a format nobody documents, so the tools sign in as one more
device of the operator, with the library Telethon. A person does this once in the Terminal, with an id and
a key from my.telegram.org and the code Telegram sends. The session is a file that gives access to
the whole account. Only the Mac's user can read it, and the sandbox cannot reach it. The server has functions that read, and
no others. Each call opens the session and closes it, because two of Hermes's processes start the server.

Telegram sends its sign-in codes to a chat of its own (id 777000). With a code, text that steers Hermes could sign
in elsewhere as the operator and write. So that chat is in no list and cannot be read, by id either.

**Chats that are up to date.** Signal and WhatsApp get new messages only while they run, and nothing starts them after
a reboot. When one is not running, its tools start it in the background and say to ask again in a minute.

**What a person has to do.** Link Signal with a phone, allow the Keychain question, sign in to Telegram. The how-to page
for the Mac's apps gets both, and tells the operator to turn on Telegram's two-step password, because Telegram can also
send a code by SMS or mail. Until then each tool says what is missing.

It works when, after those steps, Hermes tells the operator on Telegram what was said in a Signal chat and in one
of their Telegram chats, and both still show as unread on the phone. Before them, it works when each tool names
the missing step at once.

## Problems

- P1: Hermes cannot read the operator's Signal and Telegram chats.

## Goals

- G1: Hermes answers questions about the operator's own chats without being able to write in them.

## Outcomes

### O1: Hermes on Telegram reads the operator's Signal and Telegram chats, and leaves them unread and unanswered
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/mac-tools/server.py`, `new:applications/mac-tools/main.swift`, `bootstrap/roles/macos_hermes/tasks/main.yml`, `bootstrap/roles/macos_hermes/defaults/main.yml`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `new:docs/how-to/let-hermes-use-your-mac-apps.md`
- checked by: tests on an encrypted Signal database and a stand-in for Telegram, both made for them, and a live call of each tool
- seen by: operator

## Could invalidate this plan

- R1: The Python that MacTools runs has no build of SQLCipher or Telethon for an Intel Mac. It has both: spike:hermes-reads-signal-and-telegram/1.
- R2: Asking for Signal's key without a person at the screen hangs instead of failing at once. It fails in half a second: spike:hermes-reads-signal-and-telegram/1.
- R3: Signal Desktop has no database, or no key in the Keychain, that another program can find. It has both before a phone is linked: spike:hermes-reads-signal-and-telegram/1.
- R4: An update of MacTools loses its access to Signal's key, so a person has to click again. It would, in the Keychain (spike:hermes-reads-signal-and-telegram/3), so the app keeps the key in a file.
