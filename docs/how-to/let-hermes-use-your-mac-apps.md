---
description: "Allow Hermes on the MacBook to read your calendar, reminders, contacts, mail, notes, messages, WhatsApp and files, and check that it can."
sources:
  - resource: applications/mac-tools
  - resource: bootstrap/roles/macos_hermes/tasks/main.yml
---

# How to let Hermes use your Mac apps

## Introduction

Let Hermes answer questions about your day, your mail and your chats, add events and
reminders, and leave mail drafts. It never sends or deletes anything, and it does this only
in your Telegram chat with it. macOS asks a person for each permission, on the Mac's screen.
You do this once: an update of the app keeps the permissions.

## Prerequisites

- The MacBook, [set up](../../.okf/nodes/macbook.md#set-it-up) and in front of you.
- Your accounts on that Mac, under System Settings, Internet Accounts. A Microsoft 365
  account goes there as Microsoft Exchange. Hermes sees only what is in Apple's own Mail,
  Calendar and Contacts, so an account that is only in Outlook stays out of its reach.
- Your messages, if Hermes should read them: sign in to Messages.
- The phone with your WhatsApp, if Hermes should read it.

## Directions

### Step 1: Open MacTools

Open Finder, then Applications, and double-click MacTools. macOS asks for Calendar,
Reminders, Contacts, Mail and Spotify. Choose the full access each time. Mail and Spotify
open if they were closed.

The app has no window. When the questions stop, System Settings opens at Full Disk Access.

### Step 2: Turn on Full Disk Access

Turn on MacTools in that list. If it is missing, press the plus button and pick MacTools
from Applications. This lets Hermes read mail, notes, messages, WhatsApp and your Desktop,
Documents and Downloads folders.

### Step 3: Link WhatsApp

Open WhatsApp on the Mac and scan its code with your phone, under Linked devices. Wait until
your chats show. Skip this step if Hermes should not read WhatsApp.

### Step 4: Ask Hermes

Send Hermes this on Telegram:

```text
Which permissions do your Mac tools have? Then tell me my events for tomorrow.
```

You should see `allowed` for the calendar, reminders, contacts and full disk access, and
your events. If a permission is refused, open System Settings, Privacy & Security, and turn
on MacTools under the name Hermes gives.

## Additional resources

- [ADR 0081](../../.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md):
  what Hermes may do with these apps, and the risks.
- [Hermes, the agent gateway](../../.okf/components/hermes.md#the-mac-s-apps): how the tools
  work.
