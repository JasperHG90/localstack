---
type: spike
title: Spike openobserve-model-provider/1
description: at the production OpenObserve Enterprise digest, can Bifrost be registered as an openai provider (LAN IP vs loopback forwarder under the SSRF guard), does an LLM-judge scorer score through live Bifrost on the openobserve key, and do PUTs update in place keeping the saved key?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:13:45+00:00'
slug: openobserve-model-provider
n: 1
outcome_written: true
---

# Spike openobserve-model-provider/1

at the production OpenObserve Enterprise digest, can Bifrost be registered as an openai provider (LAN IP vs loopback forwarder under the SSRF guard), does an LLM-judge scorer score through live Bifrost on the openobserve key, and do PUTs update in place keeping the saved key?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/judge_spike.sh
```

## Outcome

Ran against a local OpenObserve Enterprise at the production digest (commit 511456cd, the same commit the live instance reports at /config), with live Bifrost and the `openobserve` virtual key. The key was never printed.

- The SSRF guard refuses a provider endpoint on a private IP (`http://192.168.2.50:8080/v1`), even with `ZO_SSRF_ALLOWED_CIDRS=192.168.2.50/32`: that allowlist covers only send-only destinations. So the provider cannot point at Bifrost's LAN address directly.
- With `ZO_SSRF_ALLOW_LOOPBACK=true` and a socat forwarder on 127.0.0.1:18080 to Bifrost, an `openai` provider registers (`endpoint` is normalised to `.../v1/chat/completions`, `isDefault: true`, auth masked).
- An LLM-judge scorer test with a numeric score config scores through Bifrost (`valueNumeric: 1.0`, `modelUsed: deepseek-v4.1-flash`) in 3 of 3 runs, when the template names the output keys (`score`, `reasoning`). Without them, 2 of 3 runs answered `{"rating": 1}` and gave no score: OpenObserve sends a strict `json_schema` response_format, and deepseek-v4.1-flash through Bifrost does not enforce it. That is a note for whoever writes scorer templates, not a blocker.
- PUT /providers/{id} updates in place (same id, one provider), and a PUT with an empty `authConfig` keeps the saved key (the judge still scored after it).

Settles R1: the design is loopback forwarder plus `ZO_SSRF_ALLOW_LOOPBACK`, not a LAN endpoint. Rules out `ZO_SSRF_ALLOWED_CIDRS` as the fix.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/judge_spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/judge_spike.sh`, which the command used
