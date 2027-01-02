---
type: decision
title: "ADR 0081: Hermes reads the operator's apps through one signed app"
description: "One signed app holds the macOS permissions and reads the operator's apps for Hermes, in the operator's Telegram chat only."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T19:29:52Z
status: stable
sources:
  - resource: "applications/mac-tools"
  - resource: "deployments/applications/services/hermes/mac_tools_guard.py"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md
verified:
  - by: human:JasperHG90
    at: 2026-12-30T19:30:06Z
---

# ADR 0081: Hermes reads the operator's apps through one signed app

## Context

Hermes moved to a MacBook so that it can work with the operator's apps: calendar, reminders,
contacts, mail, notes, messages and WhatsApp. macOS gives such access to an app, after a
person allows it on the screen. It refuses a program that it counts as part of Nomad.

Hermes runs without approvals, and other agents, mails and cron jobs can start it too. A mail
or a message can carry hidden instructions for the model.

### Who this affects

The operator, whose data this is. Anyone who adds a tool for an app on the Mac.

## Decision

One small app of our own, `MacTools.app`, holds every permission. Hermes starts its MCP server
through the app. The operator chose: read all, write some.

A bought helper (LMCP) costs money every month. Full Disk Access for Nomad or Hermes needs no
app, but every job and tool on the Mac would get it.

- The app **MUST** be the only program of ours with these permissions.
- The app **MUST** run only the server inside its own bundle.
- The tools **MUST NOT** send or delete anything. They **MAY** write events, reminders and
  mail drafts, and control Spotify.
- The tools **MUST NOT** change an event that has guests, because the calendar server mails them.
- Hermes **MUST** refuse the tools to every session but the operator's Telegram chat. The
  plugin `mac_tools_guard` does this for each call. A list of toolsets is not enough, because a
  cron job names its own.
- The app **MUST** be signed with a certificate that stays on the Mac, so that an update keeps
  the permissions.

## Consequences

### What becomes easier

- The operator can ask Hermes about their day, mail and chats.
- A new app is one more function in one server, and at most one more click.

### What becomes harder

- Mail, Notes, Messages and WhatsApp have no interface for reading. The server reads their
  databases, and an update of an app can break that.
- A cron job cannot read mail or the calendar.

### Risks we accept

- Text in a mail or a message can steer the model. On Telegram Hermes also has the web and a
  shell, so it could leak what it reads. Only the prompt forbids that.
- Messages and mail also hold sign-in codes for other services.
- Any program that runs as the Mac's user, outside the sandbox, can start `MacTools serve`
  and read all of it without the plugin. The model's own code cannot: it runs in the sandbox.
- If Hermes does not load the plugin, other sessions can use the tools. A test checks that the
  configuration enables it.

## Revisit when

- Hermes can ask for approval in Telegram before a single tool runs.
- A job without a person in the chat has to read these apps.

## Corrections

- 2026-12-30: the server also reads Signal and the operator's own Telegram chats. That adds two
  files in `~/Library/Application Support/MacTools`, which only the Mac's user can read:
  `signal-secret`, which opens Signal's database, and `telegram.session`, which gives access to
  the whole Telegram account. A program that runs as that user, outside the sandbox, can use
  both. The operator can end the Telegram session on their phone, under Devices.
- 2026-12-31: the server also runs shortcuts, which can send or delete. That exception is
  [ADR 0082](/decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md).
- 2026-12-31: for voice memos the server starts `transcribe.py` and whisper from Hermes's own
  folder, outside the bundle. They get the app's permissions, as the Python that runs the server
  already does. The same user owns them all.
- 2027-01-01: a scheduled job may read these apps too, when it can do nothing else. That
  exception is
  [ADR 0090](/decisions/0090-a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md).
- 2027-01-01: the Telegram chat is not enough. Hermes also starts turns there by itself, for
  `/loop` or when a background process ends, and text from outside can steer those. So the
  plugin lets a turn use these apps only when a message from the operator started it.
