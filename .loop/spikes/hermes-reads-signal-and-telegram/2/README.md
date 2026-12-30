---
type: spike
title: Spike hermes-reads-signal-and-telegram/2
description: Does a Keychain item that MacTools stores itself stay readable, without a person, after an update signed with the same certificate?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:26:52+00:00'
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

**Wrong test, see spike:hermes-reads-signal-and-telegram/3.** Build 2 read the item of build 1, but the keychain was in `/tmp`, where macOS does not check which build asks: a list that excluded both builds stopped neither. In the folder of the login keychain, build 2 is refused.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/partition.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/sigtry/partition.sh`, which the command used
