---
type: spike
title: Spike mac-tools-window/5
description: 'Live record of the installed app: window in front, its states against macOS and the files, serve and permissions kept, Maps without a Dock icon, and one button.'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:04:09+00:00'
slug: mac-tools-window
n: 5
outcome_written: true
---

# Spike mac-tools-window/5

Live record of the installed app: window in front, its states against macOS and the files, serve and permissions kept, Maps without a Dock icon, and one button.

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/live-all.sh
```

## Outcome

Everything held on the installed app, built from the same sources as the worktree (the hashes match). This is the live record for eval rows r13, r14 and r15. loopctl keeps `.loop/plans/` for plans, so the record is here.

**Against the plan.** R1 says `LSUIElement` goes, after spike 4. It stays. In a test after the plan review, `MacTools call maps_travel` without it showed a Dock icon for as long as it ran, and Hermes makes such a call for each Maps question. With `LSUIElement`, `orderFrontRegardless()` and `activate(ignoringOtherApps: true)`, the window came in front of Shortcuts, Finder and System Settings.

**r13, the window.** A normal open without `-n`, with Finder in front, made MacTools the front app. Calendar, Reminders, Contacts and Full Disk Access were allowed, as the `permissions` tool says. Mail was allowed. Spotify was closed, and it was not running. Signal was set up and its file is there. Telegram was not set up and its files are missing.

**r13, the buttons.**
- `Open and ask` beside Spotify, pressed: Spotify opened, the state became allowed and the button went away. macOS had the permission already, so it showed no question.
- Close, pressed: the window's process ended.
- `Ask macOS` and `Open Settings` were not on the screen, because no permission was unasked or refused. Taking one away to see them would cost the operator a click.
- `Copy the secret` and `Copy the command` were not pressed. The first can make macOS ask for the Mac's password. The second replaces the operator's clipboard.

**r14, Hermes.** Before the update the installed app reported the same four permissions as allowed and 33 tools. After it, `serve` gave the same before the window opened, while it was open and after it closed. No call was refused, and a lost permission would have refused one. During a trip between two public landmarks MacTools was `accessory`, which has no Dock icon, or no app at all.

**r15, the lists.** All 33 tools in the server's order, with the mark on `shortcuts_run` alone. One shortcut, as the server gives. Version 1.0, as in `Info.plist`. Built at 11:44, and the file is from 11:44:22. The certificate's name matches openssl, and its end, 19:39:55 GMT, is 20:39 on the Mac.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/live-all.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/live-all.sh`, which the command used
- `files/live-window.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/live-window.sh`, which the command used
- `files/press.js`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/press.js`, which the command used
