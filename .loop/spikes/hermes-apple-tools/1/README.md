---
type: spike
title: Spike hermes-apple-tools/1
description: Does a self-signed app keep the identity macOS stores with a permission after an update, and does a program it starts count as the app?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:49:01+00:00'
slug: hermes-apple-tools
n: 1
outcome_written: true
---

# Spike hermes-apple-tools/1

Does a self-signed app keep the identity macOS stores with a permission after an update, and does a program it starts count as the app?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/signspike.sh
```

## Outcome

Yes to both, so it settles R1 and R2.

- **Updates.** Signed with a certificate made on the Mac, macOS describes the app by its bundle id and that certificate, not by a hash of its code. A second, different build meets the first one's requirement, which is what macOS compares with a stored permission. An ad hoc signature has no such requirement: its identity changes with every build.
- **Who holds the permission.** After `responsibility_spawnattrs_setdisclaim` the app is responsible for itself, not Nomad or ssh, and a program it starts counts as the app. So Full Disk Access for the app reaches the server it starts and does not reach Nomad or Hermes.
- `codesign` finds the certificate only while its keychain is in the user's search list. The script adds it and puts the list back.

Not tested: a real grant that outlives an update. That needs a click on the Mac's screen.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/signspike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/signspike.sh`, which the command used
