---
type: spike
title: Spike openobserve-bifrost-llm/8
description: with the plan's env (sandbox off, default seccomp, opencode fetches off, hard 1100 MiB cap), does o2-ai v1.2.0 fit jetson-orin-nano's live room, take OpenObserve's question and sre-rca through the gateway with body model ollama/deepseek-v4.1-flash, and reach no host but the gateway, OpenObserve, loopback and registry.npmjs.org?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:24:59+00:00'
slug: openobserve-bifrost-llm
n: 8
outcome_written: true
---

# Spike openobserve-bifrost-llm/8

with the plan's env (sandbox off, default seccomp, opencode fetches off, hard 1100 MiB cap), does o2-ai v1.2.0 fit jetson-orin-nano's live room, take OpenObserve's question and sre-rca through the gateway with body model ollama/deepseek-v4.1-flash, and reach no host but the gateway, OpenObserve, loopback and registry.npmjs.org?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py --cap 1100 --cpu 1000 --env O2_OPENCODE_GUARD_BANNER_TIMEOUT=300
```

## Outcome

Yes, 12/12. Local arm64 Docker, o2-ai v1.2.0 index `sha256:7b884251...` with the plan's env, Docker's default seccomp profile (no `seccomp=unconfined`), `--memory 1100m --memory-swap 1100m`, unlicensed OpenObserve v1.2.0 at the production digest, a fake gateway in place of Bifrost.
- R1: ready in about 75 s. Peak anon 920 MiB, no `oom_kill`, still running at the end, through startup, one question and one AutoInvestigate run. Live Prometheus: jetson-orin-nano 1155 MB and 5368 MHz unallocated, firebat 9115 MB but 0 MHz CPU, orangepi4a 40 MB.
- R2 on v1.2.0: both question calls went to `/v1/chat/completions` with `Bearer` auth and body `model` `ollama/deepseek-v4.1-flash` (`x-ai-eg-model` the same).
- R3: no license key, config reports `ai_enabled` true and `ai_assistant` enabled, the question came back with the gateway's answer, an incident started an `sre-rca` run that reached the agent and the gateway (it failed only because the fake gateway writes no report), and the agent refused `sre-rca` with no secret or a wrong one (401, 401). `O2_REQUIRE_INTERNAL_SECRET=true` did not stop startup with the secret set.
- R4: the agent's netns reached the gateway, OpenObserve, loopback (4096 opencode, 8000 itself) and `registry.npmjs.org` at startup, nothing else. `models.opencode.ai` is gone with `OPENCODE_DISABLE_MODELS_FETCH=1`; `openobserve.ai` and `raw.githubusercontent.com` are gone with `O2_DOCS_URL=""` and `LITELLM_LOCAL_MODEL_COST_MAP=True`.
Two runs before this one, not recorded as spikes, shaped the env: with `NPM_CONFIG_REGISTRY` and `BUN_CONFIG_REGISTRY` pointed at a dead port the agent started but every chat turn failed and never reached the gateway, because opencode installs the gateway provider's SDK from npm at start, so npm cannot be blocked by config. And at the default 90 s `O2_OPENCODE_GUARD_BANNER_TIMEOUT` one start timed out while npm was slow, hence 300.
Limits: a fake gateway, so no real model output sizes; a faster host than jetson; one question and one RCA run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_r134.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py`, which the command used
- `files/fakegw.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/fakegw.py`, which the command used
