---
type: spike
title: Spike openobserve-bifrost-llm/7
description: does unlicensed OpenObserve Enterprise v1.2.0 (production digest) turn AI on with O2_AI_ENABLED, O2_AGENT_URL and a matching internal secret, and hand an assistant question and an AutoInvestigate (sre-rca) run to the current o2-ai agent?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:21:22+00:00'
slug: openobserve-bifrost-llm
n: 7
outcome_written: true
---

# Spike openobserve-bifrost-llm/7

does unlicensed OpenObserve Enterprise v1.2.0 (production digest) turn AI on with O2_AI_ENABLED, O2_AGENT_URL and a matching internal secret, and hand an assistant question and an AutoInvestigate (sre-rca) run to the current o2-ai agent?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r3r4/o2ai_spike.py --risk r3
```

## Outcome

All 9 checks passed, but against the wrong agent: `AI_IMG` was `ghcr.io/openobserve/o2-ai@sha256:f55a13fc...`, the `latest` tag of 2026-12-09, not the v1.2.0 index the plan pins. So it does not settle R3 or R4 for v1.2.0; spike:openobserve-bifrost-llm/8 reruns it on v1.2.0.
What it did show, on that build, with unlicensed OpenObserve v1.2.0 at the production digest: `/api/license` has no key, config reports `ai_enabled` true and `ai_assistant` enabled, a question went OpenObserve to agent to the fake gateway and back, an incident started an `sre-rca` run that reached the agent, and the agent answered 401 to `sre-rca` with no secret or a wrong one.
Egress from the agent's netns, with no mitigations: `raw.githubusercontent.com` at startup (LiteLLM's cost map; `LITELLM_LOCAL_MODEL_COST_MAP=True` stops it) and `openobserve.ai` during the question (the `fetch_openobserve_docs` tool; `O2_DOCS_URL=""` turns it off). Loopback 11434 and 1234 were probed (local model servers), nothing answered.
OpenObserve itself reached `e1.zinclabs.dev`, `geoip.zinclabs.dev` and `raw.githubusercontent.com` at startup (context only; ADR 0045 keeps its telemetry on).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_spike.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r3r4/o2ai_spike.py`, which the command used
- `files/fakegw.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-o2ai-r3r4/fakegw.py`, which the command used
