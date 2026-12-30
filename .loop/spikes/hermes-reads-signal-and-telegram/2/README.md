---
type: spike
title: Spike hermes-reads-signal-and-telegram/2
description: Does a Keychain item that MacTools stores itself stay readable, without a person, after an update signed with the same certificate?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:24:40+00:00'
slug: hermes-reads-signal-and-telegram
n: 2
outcome_written: true
---

# Spike hermes-reads-signal-and-telegram/2

Does a Keychain item that MacTools stores itself stay readable, without a person, after an update signed with the same certificate?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/sigtry/partition.sh
```

## Outcome

- **Yes.** Build 1 of a self-signed program added an item with `SecItemAdd`. Build 2, with other code and the same certificate and identifier, read it with interaction off. A program with another signature got -25293.
- **Not settled:** whether macOS's "Always Allow" on an item of another app, such as Signal's, survives an update of MacTools. The test's partition lists did not show or change anything, so they prove nothing.
- **So the plan does not depend on it.** A person allows the question once, when they open the app, and the app stores its own copy of the key. The tools read only that copy.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/partition.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/sigtry/partition.sh`, which the command used
