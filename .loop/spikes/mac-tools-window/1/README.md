---
type: spike
title: Spike mac-tools-window/1
description: Does a SwiftUI window build with Apple's command line tools, open with its content, and keep the permissions a person gave?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:29:26+00:00'
slug: mac-tools-window
n: 1
outcome_written: true
---

# Spike mac-tools-window/1

Does a SwiftUI window build with Apple's command line tools, open with its content, and keep the permissions a person gave?

The command exited 255:

```
/tmp/claude-1000/s/239563633393/scratchpad/win-spike.sh
```

## Outcome

It does. On macOS 26.7.5 with Apple's command line tools (Swift 6.3.3) and no Xcode, `swiftc` built `main.swift` and `window.swift` into one app. `build.sh` signed it with the certificate that is on the Mac.

- **Permissions stay.** The copy and the installed app both reported Calendar, Reminders, Contacts and Full Disk Access as allowed, and both served 33 tools.
- **The window opens with its content.** The recorded run ended with exit 255 before it read the window: reading 33 rows one by one passed the script's own limit of 50 seconds. A faster read of the same open window, two minutes later, gave every part: six permissions, all allowed; Signal and Telegram, not set up; 33 tools, with the mark on `shortcuts_run`; one shortcut; the version and the certificate.

Two lessons for the build. An earlier copy that loaded only when it came to the front stayed empty when Finder kept the front, so load at launch too. The first line of a tool's help often ends in the middle of a sentence, so show the first sentence.

Not tried: the buttons that ask macOS, because every permission was given already.

This settles R1 and R2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/win-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/win-spike.sh`, which the command used
- `files/mtwin.js`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mtwin.js`, which the command used
- `files/window.swift`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/window-spike/window.swift`, which the command used
