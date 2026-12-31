---
type: spike
title: Spike hermes-update-1-1/2
description: 'Live record: does Hermes 1.1.2 on the MacBook answer with its tools, limits, connections, cron jobs and data, and is the way back there?'
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:10:39+00:00'
slug: hermes-update-1-1
n: 2
outcome_written: true
---

# Spike hermes-update-1-1/2

Live record: does Hermes 1.1.2 on the MacBook answer with its tools, limits, connections, cron jobs and data, and is the way back there?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/live11b.sh
```

## Outcome

Hermes 1.1.2 runs live on the MacBook since 2026-12-30 23:29 UTC, and every point of row r8 holds.

- Both processes start from the 1.1.2 folder, at the tag's commit. `/health` is ok and gives its version as `unknown`, as 0.23.4 did.
- The sandbox's shell and an OpenViking tool answer; the guard refuses `mac` over the API, with 31 tools of that server registered. Telegram, mail, A2A, webhook and API are connected. A task over agentgateway got its reply. The dashboard answers at its edge name.
- 16 cron jobs, 12 enabled, as before. `Daily reflect` ran after the switch and ended ok.
- `delegation.max_iterations` is still 250 after the start.
- The copy `data-0.23.4` is at schema 33 with 3,239 sessions, the live data at 35.
- Plugins: 59 found and 57 enabled, against 63 and 59 before. Compared by folder, 1.1.2 bundles none that 0.23.4 lacked, and dropped ten: google_meet, byterover, retaindb, gemini, solstice, dingtalk, feishu, qqbot, wecom, weixin and teams_pipeline were in 0.23.4 only. No tool name starts with `mobile_`.

The webhook answers 404 to a request with a bad signature: v1.1.2 does that on purpose, and logs `Invalid signature for route cluster-maintainer`. A signed one was not sent, because it goes to the operator's Telegram.

What went wrong first: with only the names in `plugins.disabled`, the first start fetched `google`, `qqbot` and `weixin`, which Hermes's online catalog calls default, and made an environment of its own that the gateway then ran from. `security.allow_lazy_installs: false` stops both. The three plugins and that environment were deleted, after a check that the copy from before the switch had none of them.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/live11b.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/live11b.sh`, which the command used
- `files/live11.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/live11.sh`, which the command used
- `files/ask.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/ask.sh`, which the command used
