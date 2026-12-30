---
type: spike
title: Spike hermes-codes/2
description: 'Live after the rollout: does the sandbox build Go and Rust, push only hermes/ branches, and does each new chat tool work once?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:45:29+00:00'
slug: hermes-codes
n: 2
outcome_written: true
---

# Spike hermes-codes/2

Live after the rollout: does the sandbox build Go and Rust, push only hermes/ branches, and does each new chat tool work once?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/liverun.sh
```

## Outcome

Yes, all of it, on 2026-12-30 with image 0.1.4 and this ticket's `config.yaml` live.

- In the sandbox, over the ssh Hermes uses: a Go and a Rust program were built and ran, a Word file became a PDF, and no environment variable is named after a token, secret or key.
- A push to `hermes/sandbox-check` reached GitHub and was deleted again. A push to `main` was refused with the reason.
- `session_search`, `delegation`, `todo`, `vision` and `tts` each worked once.

The chat tools ran through `hermes chat` on the Mac with the live config, not through Telegram, so a photo or a voice reply in Telegram itself is not shown here. The command of eleven minutes that the script starts had not ended when this was written.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/liverun.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/liverun.sh`, which the command used
- `files/livebuild.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/livebuild.sh`, which the command used
