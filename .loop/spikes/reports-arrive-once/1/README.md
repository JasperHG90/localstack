---
type: spike
title: Spike reports-arrive-once/1
description: Does Hermes 1.1.2 deliver a repeated report once when it carries the Standard Webhooks signature, which covers webhook-id, on the lab's two routes and with their present secrets?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:30:50+00:00'
slug: reports-arrive-once
n: 1
outcome_written: true
---

# Spike reports-arrive-once/1

Does Hermes 1.1.2 deliver a repeated report once when it carries the Standard Webhooks signature, which covers webhook-id, on the lab's two routes and with their present secrets?

The command exited 0:

```
sh /tmp/claude-1000/s/475945622556/scratchpad/spike-once/run.sh
```

## Outcome

Settles the risk: it does not hold. Hermes 1.1.2 at the commit the MacBook runs, offline, with the lab's rendered config, its real webhook adapter and its receipts on disk. The gateway runner and the Telegram connection were made up.

- With today's `X-Webhook-Signature-V2`, a repeat with the same `webhook-id` and a new timestamp is sent twice, on both routes. Hermes builds the id from the timestamp and the body, and ignores ours.
- With `webhook-signature` (Standard Webhooks: base64 HMAC-SHA256 of `ID.TIMESTAMP.BODY`, after `v1,`), the repeat is sent once and answered 200 `duplicate`, on both routes. The pin `signature: "generic"` accepts it, and the present secrets work as they are.
- The id is still known after a restart of the webhook. A new id is sent again.
- Refused with 404: the other route's secret, another id than the signed one, a timestamp of 301 seconds ago.
- When Telegram refuses the text, Hermes answers 502 and forgets the id, so a second try with the same id is tried again (502 twice, no `duplicate`). `_handle_deliver_only` in `gateway/platforms/webhook.py` releases it on every failure. So one id can serve all tries of a report.

Limits: not tried through agentgateway or with the real Telegram. The Go code that signs is not part of this check.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-once/run.sh`, which the command used
- `files/check.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-once/check.py`, which the command used
