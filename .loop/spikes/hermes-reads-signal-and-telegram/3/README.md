---
type: spike
title: Spike hermes-reads-signal-and-telegram/3
description: In the folder of the login keychain, does an item that a self-signed app stores stay readable, without a person, after an update with the same certificate?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:26:50+00:00'
slug: hermes-reads-signal-and-telegram
n: 3
outcome_written: true
---

# Spike hermes-reads-signal-and-telegram/3

In the folder of the login keychain, does an item that a self-signed app stores stay readable, without a person, after an update with the same certificate?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/sigtry/partition.sh
```

## Outcome

- **No.** With the test keychain in `~/Library/Keychains`, build 2 with the same certificate gets -25293 on the item build 1 stored. macOS ties the item to the exact build.
- **The control works here:** with a list that holds only Signal's team, build 1 is refused too, and with its own hash added it reads again.
- **This replaces the answer of spike 2,** whose keychain was in `/tmp`, where macOS does not apply this check.
- **So the key cannot stay in the Keychain** unless a person clicks after every update. The app writes it to a file only the Mac's user can read.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/partition.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/sigtry/partition.sh`, which the command used
