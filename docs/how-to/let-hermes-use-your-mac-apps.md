---
description: "Allow Hermes on the MacBook to read your calendar, reminders, contacts, mail, notes, chats, voice memos and files, let it run your shortcuts, and check that it can."
sources:
  - resource: applications/mac-tools
  - resource: bootstrap/roles/macos_hermes/tasks/main.yml
---

# How to let Hermes use your Mac apps

## Introduction

Let Hermes answer questions about your day, your mail and your chats, add events and
reminders, and leave mail drafts. It never sends or deletes anything itself. The exception is
your own shortcuts, which do what you built them to do. It does all this only in your Telegram
chat with it. macOS asks a person for each permission, on the Mac's screen.
You do this once: an update of the app keeps the permissions.

## Prerequisites

- The MacBook, [set up](../../.okf/nodes/macbook.md#set-it-up) and in front of you.
- Your accounts on that Mac, under System Settings, Internet Accounts. A Microsoft 365
  account goes there as Microsoft Exchange. Hermes sees only what is in Apple's own Mail,
  Calendar and Contacts, so an account that is only in Outlook stays out of its reach.
- Your messages, if Hermes should read them: sign in to Messages.
- The phone with your WhatsApp, Signal or Telegram, for the ones Hermes should read.

## Directions

### Step 1: Open MacTools

Open Finder, then Applications, and double-click MacTools. macOS asks for Calendar,
Reminders, Contacts, Mail and Spotify. Choose the full access each time. Mail and Spotify
open if they were closed.

The app has no window. When the questions stop, System Settings opens at Full Disk Access.

### Step 2: Turn on Full Disk Access

Turn on MacTools in that list. If it is missing, press the plus button and pick MacTools
from Applications. This lets Hermes read mail, notes, messages, WhatsApp, voice memos and your
Desktop, Documents and Downloads folders. Voice memos from your phone show up after you open
Voice Memos on the Mac once.

### Step 3: Link Signal

Open Signal on the Mac and scan its code with your phone, under Linked devices. Then open
MacTools again. macOS asks whether MacTools may use `Signal Safe Storage`: type the Mac's
password and choose Always Allow. Skip this step if Hermes should not read Signal.

### Step 4: Link WhatsApp

Open WhatsApp on the Mac and scan its code with your phone, under Linked devices. Wait until
your chats show. Skip this step if Hermes should not read WhatsApp.

### Step 5: Sign in to Telegram

First turn on a password for your account, on your phone under Settings, Privacy and
Security, Two-Step Verification. Without it, anyone who reads a code from Telegram can sign
in as you, and codes can also arrive by SMS or mail, which Hermes reads.

Make an app at [my.telegram.org](https://my.telegram.org), under API development tools. Then
run this in the Terminal on the Mac, and give it the `api_id` and `api_hash` of that app,
your phone number, the code and your password:

```sh
/Applications/MacTools.app/Contents/MacOS/MacTools telegram
```

You should see `Signed in`. Skip this step if Hermes should not read your own Telegram chats.

### Step 6: Choose the shortcuts Hermes may run

Open Shortcuts on the Mac, make a folder called `Hermes`, and put the shortcuts in it that
Hermes may run. It sees no others. Run each one once yourself, and choose Always Allow if macOS
asks something. Skip this step if Hermes should not run any.

Hermes asks you in Telegram before each run. Choose Allow Once for a shortcut that sends or deletes
something. After `Session` or `Always` the shortcut runs without a question when it gets the
same input, also after you edited it. `Session` lasts for that conversation.

### Step 7: Ask Hermes

Send Hermes this on Telegram:

```text
Which permissions do your Mac tools have? Then tell me my events for tomorrow.
```

You should see `allowed` for the calendar, reminders, contacts and full disk access, and
your events. Try `Which shortcuts can you run?` too. If a permission is refused, open System
Settings, Privacy & Security, and turn on MacTools under the name Hermes gives.

## Additional resources

- [ADR 0081](../../.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md):
  what Hermes may do with these apps, and the risks.
- [ADR 0082](../../.okf/decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md):
  why it may run shortcuts.
- [Hermes, the agent gateway](../../.okf/components/hermes.md#the-mac-s-apps): how the tools
  work.
