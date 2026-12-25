---
type: spike
title: Spike openobserve-ollama-models/1
description: 'what does live Bifrost''s GET /v1/models return on the openobserve virtual key and without a key: filtered by the key''s allowed_models, and how many ollama/ ids?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T12:53:44+00:00'
slug: openobserve-ollama-models
n: 1
outcome_written: true
---

# Spike openobserve-ollama-models/1

what does live Bifrost's GET /v1/models return on the openobserve virtual key and without a key: filtered by the key's allowed_models, and how many ollama/ ids?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/ollama-models/catalog_spike.sh
```

## Outcome

Live Bifrost answers `GET /v1/models` on the openobserve virtual key (sent as `Authorization: Bearer`, through curl's stdin) with 200 and 27 ids, all `ollama/...`, shaped `{"data":[{"id","created","owned_by"}],...}`. The key today allows only `deepseek-v4.1-flash`, yet the list holds all 27: Bifrost filters `/v1/models` by the key's providers (only ollama shows) but not by `allowed_models`. Without a key it answers 401 `virtual_key_required`.

So the push script can read the catalog at apply time with the openobserve key and filter ids on the `ollama/` prefix, and the result does not depend on whether the key change has applied yet. Once the key allows `*`, the wildcard admits exactly the catalog models (services.tf comment on the hermes key), so every listed id is one the key may call. Settles R1. It does not prove every listed model answers; the live scorer test on a non-deepseek model checks one.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/catalog_spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/ollama-models/catalog_spike.sh`, which the command used
