---
type: spike
title: Spike hermes-reads-signal-and-telegram/1
description: On the MacBook, do SQLCipher and Telethon load, does asking for Signal's key fail at once without a person, and does Signal Desktop have its database there?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:18:28+00:00'
slug: hermes-reads-signal-and-telegram
n: 1
outcome_written: true
---

# Spike hermes-reads-signal-and-telegram/1

On the MacBook, do SQLCipher and Telethon load, does asking for Signal's key fail at once without a person, and does Signal Desktop have its database there?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/sigtry/spike.sh
```

## Outcome

- **R1 is settled.** sqlcipher3 0.7.0 has a wheel for Python 3.14 on an Intel Mac, and Telethon 1.46.0 is plain Python. Both load, and a database opens read-only while its writer is still open.
- **R2 is settled.** With `SecKeychainSetUserInteractionAllowed(false)` the question for `Signal Safe Storage` fails in 0.4 seconds with status -25293. A missing item gives -25300 by Apple's list of codes, so the two can be told apart.
- **R3 is settled.** Signal Desktop 8.39.3 made `sql/db.sqlite` and `config.json` with an `encryptedKey` on its first start, before any phone was linked, and its item is in the login keychain.
- **Not shown:** opening Signal's own database. It needs a person to allow the Keychain question on the Mac's screen. The way Signal uses the key is read from its source at v8.39.3: Electron's `safeStorage`, then a raw SQLCipher key.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/sigtry/spike.sh`, which the command used
- `files/key.swift`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/sigtry/key.swift`, which the command used
