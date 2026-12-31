---
type: plan
title: 'Plan: mac-tools-window'
description: "MacTools opens a window that shows what Hermes may use on the MacBook and what is still missing."
slug: mac-tools-window
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-shortcuts-memos-maps]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:09:05+00:00'
---

# mac-tools-window

Relayed from: none

## Intent

The operator said on 2026-12-31 that MacTools needs a UI. Opening the app today asks for every permission
at once, opens System Settings and quits. Nothing shows what is allowed, what is linked, or what Hermes can do.

MacTools gets one window, in SwiftUI, in the same signed app. A menu bar app would run all day for something
the operator needs a few times a year. A web page would open a port to the operator's permissions. The
window opens when a person opens MacTools, and the app quits when it closes. `MacTools serve`, which Hermes
starts, stays as it is and shows no window.

The window has four parts:

- **Permissions.** Calendar, Reminders, Contacts, Full Disk Access, and control of Mail and Spotify, each
  with its state. A button asks macOS when it was never asked, and else opens the right page of System
  Settings. macOS tells the state of Mail and Spotify only while they run, so for a closed one the button
  starts it and asks. Opening the window asks for nothing by itself. The states load at launch and
  refresh when the window gets the focus.
- **Chats.** For Signal and Telegram: whether MacTools holds what it needs, and since when. A button copies
  Signal's secret again. For Telegram, which signs in through the Terminal, a button copies the command. The
  window never shows a secret or a session, only that it is there.
- **Tools.** Every tool in `server.py` with the first sentence of its help, and a mark on the one that asks the
  operator first. The list comes from `server.py` itself, so it cannot fall behind. The shortcuts in the
  folder `Hermes` are listed too.
- **About.** The version, when it was built, and the name and end date of the certificate that signed it.

The window only shows and asks. It cannot switch a tool off, because the limits are in Hermes's plugin and
configuration, in git.

It works when the operator opens MacTools and sees each state as macOS has it, while Hermes keeps its tools
and its permissions after the update.

## Problems

- P1: The operator cannot see which permissions and chat links Hermes has, or which are missing.
- P2: The operator cannot see on the Mac what Hermes can do there.

## Goals

- G1: The operator can check and complete MacTools's access from one window.
- G2: The operator can see in that window what Hermes can do, and which build of MacTools runs.

## Outcomes

### O1: Opening MacTools shows each permission and chat link, with a button for the next step
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/mac-tools/window.swift`, `applications/mac-tools/main.swift`, `applications/mac-tools/server.py`, `applications/mac-tools/build.sh`, `applications/mac-tools/Info.plist`, `docs/how-to/let-hermes-use-your-mac-apps.md`, `.okf/components/hermes.md`, `cli/tests/test_mac_tools.py`, `cli/tests/test_hermes_on_macbook.py`
- checked by: tests of the source and of the server's answer, and the states read from the open window on the Mac
- seen by: operator

### O2: The window lists Hermes's tools and shortcuts, and the version, build time and certificate
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `applications/mac-tools/server.py`, `new:applications/mac-tools/window.swift`, `cli/tests/test_mac_tools.py`
- checked by: a test that compares the answer with the tools the server registers, and the list and certificate read from the open window on the Mac
- seen by: operator

## Could invalidate this plan

- R1: The Mac has Apple's command line tools and no Xcode. They may not build a SwiftUI window with `swiftc`,
  or the window may not come to the front from an app that has no Dock icon. Settled: it builds,
  opens and shows its content (spike:mac-tools-window/1, spike:mac-tools-window/2). It comes to the front once
  `LSUIElement` is gone from `Info.plist` (spike:mac-tools-window/4).
- R2: The permissions a person gave may not survive when the app gains a window. They are tied to the
  certificate and the identifier, which both stay, but every click again would cost more than the window gives. Settled: a copy with
  the window has all four permissions without a new question (spike:mac-tools-window/1, spike:mac-tools-window/2).
- R3: Hermes keeps `MacTools serve` running from the same app. macOS could then take a normal open for the
  program that already runs, and show no window, or disturb Hermes's tools. Settled: both run side by
  side, and serve keeps answering after the window closes (spike:mac-tools-window/3, spike:mac-tools-window/4).
