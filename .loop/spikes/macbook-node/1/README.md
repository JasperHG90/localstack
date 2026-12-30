---
type: spike
title: Spike macbook-node/1
description: On the Intel MacBook set up by a playbook, can Nomad jobs read Calendar, Reminders, Mail and Notes, log in to Vault, and run a container under gVisor that cannot reach the LAN, and does the node come back after a reboot by itself?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T12:57:41+00:00'
slug: macbook-node
n: 1
outcome_written: true
---

# Spike macbook-node/1

On the Intel MacBook set up by a playbook, can Nomad jobs read Calendar, Reminders, Mail and Notes, log in to Vault, and run a container under gVisor that cannot reach the LAN, and does the node come back after a reboot by itself?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/draft/spike/run.sh
```

## Outcome

Yes to all. It settles R1, R2 and R3. The playbook that set up the Mac was a draft, run twice: the second run changed nothing.

- **Calendar and Reminders** work only through a program that macOS holds responsible for itself. A program Nomad starts counts as part of `nomad`, and macOS then refuses without a prompt (`Policy disallows prompt for Sub:{/opt/nomad/bin/nomad}`). `main.swift` starts itself again with `responsibility_spawnattrs_setdisclaim` and carries the usage texts from `Info.plist`. macOS then asked once, and the answer held after a restart of Nomad and after a reboot.
- **Mail and Notes** work with plain `osascript` from a job.
- **Messages** was refused in an earlier trial, as expected without Full Disk Access. Not settled here: it belongs to `hermes-apple-tools`.
- **Vault.** A `raw_exec` job on the Mac logs in with its Nomad identity and renders a template.
- **gVisor.** A `docker` job starts under `runsc`, Docker's default in the VM. The VM has only Nomad's alloc folder of the Mac. From a container the internet was open, and Vault, Nomad, OpenViking and the Mac's own ports were blocked. That port check ran apart from this job.
- **Reboot.** With FileVault off and automatic login on, Nomad had registered 70 seconds after boot and Docker answered too.

Not tested: an update of the helper. Its test signature was ad hoc, so macOS may ask again when the program changes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/run.sh`, which the command used
- `files/macbook-spike.nomad.hcl`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/macbook-spike.nomad.hcl`, which the command used
- `files/main.swift`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/main.swift`, which the command used
- `files/Info.plist`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/draft/spike/Info.plist`, which the command used
