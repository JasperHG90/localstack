---
type: spike
title: Spike hermes-on-macbook/1
description: Do Hermes 0.23.4, voice through whisper.cpp, the OpenViking plugin, the dashboard and the gateway run natively on the Intel MacBook?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T15:47:14+00:00'
slug: hermes-on-macbook
n: 1
outcome_written: true
---

# Spike hermes-on-macbook/1

Do Hermes 0.23.4, voice through whisper.cpp, the OpenViking plugin, the dashboard and the gateway run natively on the Intel MacBook?

The command exited 0:

```
sleep 5; ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 'bash hermes-rig/native.sh'
```

## Outcome

Yes. Built from tag v0.23.4 and its lock with Python 3.14.9, Node 26.12.1 and pnpm 12.15.0 (`rig.sh`, plus the web and terminal UI builds from upstream's Dockerfile), it runs on macOS 26.7 Intel. The `openviking_tools` provider loads, the dashboard answers 200, and the gateway runs with an empty profile in 278 MB. OpenViking and the model gateway answer by their edge names; the gateway's 403 is its answer without a token.

faster-whisper has no Intel Mac build. An `stt.providers` entry of `type: command` with PyAV 18.1.0 and whisper.cpp v1.9.6 transcribed an Ogg/Opus note correctly through Hermes's own `transcribe_audio`.

Not shown: real messages, real data, cron, A2A, or a model call. agentgateway has no Intel Mac build, so the token sidecar needs another form. Settles R1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/native.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/native.sh`, which the command used
- `files/rig.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/rig/rig.sh`, which the command used
