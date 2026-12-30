---
type: spike
title: Spike hermes-apple-tools/2
description: Can a program of ours read the text of mails, notes and messages from the databases on the Mac?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:49:03+00:00'
slug: hermes-apple-tools
n: 2
outcome_written: true
---

# Spike hermes-apple-tools/2

Can a program of ours read the text of mails, notes and messages from the databases on the Mac?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/readspike.sh
```

## Outcome

Yes, it settles R3. The spike ran over ssh, which has Full Disk Access on this Mac, and printed counts only.

- **Mail**: 68 mails of the last ten years listed and all 68 read. Six have no text, only pictures or attachments, or a body Mail has not fetched.
- **Notes**: the text of 100 notes decoded, none empty.
- **Messages**: 756 messages of 40 conversations. All but one have text or an attachment.
- **WhatsApp** has no database yet, because the app was never opened there. Its reader is written from the known layout and is not tested on real data.
- The app compiles with the `swiftc` on the Mac, and without permission it answers with what is missing and does not hang.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/readspike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/readspike.sh`, which the command used
- `files/server.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mactools/server.py`, which the command used
- `files/main.swift`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mactools/main.swift`, which the command used
- `files/check.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mactools/check.py`, which the command used
