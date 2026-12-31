---
type: verdict
title: 'Verdict: mac-tools-window plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mac-tools-window: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:32:03+00:00'
slug: mac-tools-window
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach is sound: a SwiftUI window in the same signed bundle builds without Xcode and keeps the permissions. Nothing found needs a rethink. The plan needs one revision: its facts leave out part of what the Intent promises, and the normal way to open the window, while Hermes's server runs, was not tried.

## Checked

- R1, build and content: spike 2 exits 0 on the Mac with the command line tools only, and prints all five sections of the window. Settled for that half.
- R2: both spikes show the installed app and the copy with the same four permissions and 33 tools. The copy has the same identifier and is signed by `build.sh` with the certificate on the Mac. Settled.
- The spike's `main.swift`, `server.py` and `build.sh` in the scratch folder differ from the repository only by the window, the two questions to the server and the extra source file. `Info.plist` is the same.
- `serve`, `serve-inner`, `call` and `telegram` are separate cases in `main.swift`, so replacing the default case leaves them alone.
- The role `macos_hermes` copies the whole folder `applications/mac-tools`, so a new source file reaches the Mac.
- Problems, goals and outcomes against the Intent.

## Findings

- **p1**: The Intent has four parts. O1 covers permissions and chats, and O2 covers the tools. About and the shortcuts list are in no outcome, and no problem names About. Add them to an outcome, or drop them from the Intent.
- **p2**: O2 fixes P2 by itself and helps no other outcome, so it is a `behaviour` with `needs: O1`. plan.split reads the kind, and today it sees one behaviour where the prose has two. Let a goal cover P2 as well. This does not mean the ticket must be split.
- **p3**: The scripts read the window through System Events, which works for a window behind others too. Spike 1 even notes that Finder kept the front for an earlier copy. `open -n` skips the question whether macOS starts a new process or only activates one it already counts as running. I expect a normal open to work, because `serve` never starts an NSApplication, but this is the one way the operator will open the window. A short spike answers it: run `MacTools serve` from the spike copy, then open that copy without `-n`. Does a new process show a window, is it in front, and does `serve` still answer? An operator acceptance would also settle it.

## Notes

Not findings, for the build:

- The spike shows `open the app to see` and only Open Settings when Mail or Spotify is closed. Today's `askForEverything` starts them. On a first setup MacTools is not in the Automation list yet, so the window needs a way to start the app and ask.
- `cli/tests/test_mac_tools.py` lines 1080 to 1084 pin `askForEverything` as the default and the number of calls to `copySignalSecret`. Those tests must change, and `touches` does not list them.
- The spike's `overview` always answers false for Signal and Telegram, so its `not set up` is no evidence about the real state.
