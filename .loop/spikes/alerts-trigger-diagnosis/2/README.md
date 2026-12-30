---
type: spike
title: Spike alerts-trigger-diagnosis/2
description: can an OpenObserve Enterprise v1.2.0 alert destination on loopback POST a valid A2A SendMessage (A2A-Version header, JSON-RPC body) for every [critical] alert next to Telegram, does it send resolved, and what does it do when the answer is slow or a 5xx?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T10:34:58+00:00'
slug: alerts-trigger-diagnosis
n: 2
outcome_written: true
---

# Spike alerts-trigger-diagnosis/2

can an OpenObserve Enterprise v1.2.0 alert destination on loopback POST a valid A2A SendMessage (A2A-Version header, JSON-RPC body) for every [critical] alert next to Telegram, does it send resolved, and what does it do when the answer is slow or a 5xx?

The command exited 0:

```
uv run python /tmp/claude-1000/s/475945622556/scratchpad/spike-r1/spike_r1.py
```

## Outcome

**R1 does not hold (exit 0).** Local OpenObserve at the jobspec's digest, a fake listener on 127.0.0.1:18080 in its network namespace, no gateway proxy or agentgateway in between.
- **Loopback and headers work.** With `ZO_SSRF_ALLOW_LOOPBACK=true` the destination saves and is POSTed to. Without it, creating it gives 400 "blocked by SSRF guard". All 28 POSTs carried `A2A-Version: 1.0` and `Content-Type: application/json`.
- **All 18 `[critical]` alerts were fired, none only rendered**, on invented samples, with `pending_period_sec` 0 and `frequency` 1. Only PrometheusDown's query was changed (another job name). Each body was valid JSON of the right shape with labels filled in, and the local diagnostician image took one body of each alert as a task (18/18). That handler also took role `USER`, so it does not prove the role; the script's own check does.
- **Limit: a `"`, a backslash or a line break in an alert's description breaks the JSON**, for Telegram's template too. The same characters in a label value are escaped correctly. None of the 18 descriptions holds one today.
- **Both destinations are called, each with its own template, for `firing` and `resolved`.** Only `{alert_status}` in the text tells them apart. A resolved message keeps `{instance}` unfilled, so it does not say which node recovered. Two series of one alert send two messages with the same `{alert_name}-{alert_trigger_time}`, so that is not a unique `messageId`.
- **5xx or refused:** Telegram still gets the alert, whichever is first. With one destination delivered, the failed one is not retried in the 8 minutes watched (`silence` 30), so that diagnosis is lost. When the only destination fails, it is sent again every minute.
- **Slow:** the call was still open after about 470 s, and a slow destination listed first held Telegram back. Spike 3 measures this further.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r1/spike_r1.py`, which the command used
- `files/listener.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r1/listener.py`, which the command used
