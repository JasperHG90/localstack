---
type: spike
title: Spike openobserve-ollama-models/2
description: at the production OpenObserve Enterprise digest, does a provider's availableModels limit which model an LLM-judge scorer may name in params.model?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:54:47+00:00'
slug: openobserve-ollama-models
n: 2
outcome_written: true
---

# Spike openobserve-ollama-models/2

at the production OpenObserve Enterprise digest, does a provider's availableModels limit which model an LLM-judge scorer may name in params.model?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/ollama-models/available_spike.sh
```

## Outcome

Yes, availableModels is enforced. At the production digest (enterprise, commit 511456cd) with the Bifrost provider listing only `ollama/deepseek-v4.1-flash`:

- A scorer test with no `params.model`, or with the listed model, scores through Bifrost (`valueNumeric: 1.0`, `modelUsed: deepseek-v4.1-flash`).
- A scorer test naming an unlisted model (`ollama/glm-5.3`, or a made-up id) gets HTTP 400 from OpenObserve itself before any call: `Invalid LLM provider config: Model 'ollama/glm-5.3' is not available for provider 'Bifrost'. Available models: ollama/deepseek-v4.1-flash`.
- The save check (`POST /scorers` with an unlisted model) answered 422, which is likely the spike's body shape rather than the model check, so it proves nothing either way.

So widening the Bifrost key alone would not let a scorer use another model: availableModels must list it too. The plan's push-time fill from Bifrost's catalog is needed, not cosmetic. Settles R2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/available_spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/ollama-models/available_spike.sh`, which the command used
