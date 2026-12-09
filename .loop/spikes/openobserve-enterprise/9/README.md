---
type: spike
title: Spike openobserve-enterprise/9
description: with no license key, does OpenObserve Enterprise v1.2.0 honour ZO_TELEMETRY=false (no track events), and which outbound fetches remain with ZO_MMDB_DISABLE_DOWNLOAD=true and ZO_MODEL_PRICING_ENABLED=false?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:35:00+00:00'
slug: openobserve-enterprise
n: 9
outcome_written: true
---

# Spike openobserve-enterprise/9

with no license key, does OpenObserve Enterprise v1.2.0 honour ZO_TELEMETRY=false (no track events), and which outbound fetches remain with ZO_MMDB_DISABLE_DOWNLOAD=true and ZO_MODEL_PRICING_ENABLED=false?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/spike.py quiet
```

## Outcome

**Yes: the enterprise build with no key honors `ZO_TELEMETRY=false` (exit 0).** The run set `ZO_TELEMETRY=false`, `ZO_MMDB_DISABLE_DOWNLOAD=true` and `ZO_MODEL_PRICING_ENABLED=false`. The telemetry URL still pointed at the catcher, with a 20 s heartbeat.

- Over 90 s and a shutdown there were 0 track events, and `e1.zinclabs.dev` was never looked up. `/config` reported `telemetry_enabled: false`.
- No `geoip.zinclabs.dev` fetch, and no license-server call.
- The only remaining egress was 5 GETs to `raw.githubusercontent.com/openobserve/sdr_patterns` (gen-AI mappings, semantic groups, UI fields, agent-signals taxonomy, log-pattern masking). Each has an `O2_*_URL` setting, which this run did not try.
- Ingest, search and `/api/license` (`search_allowed: true`, `blocks: []`) all worked.

This rules out a build-enforced "required" telemetry in v1.2.0. Whether the EULA still requires it is a contract question this run cannot answer. Limit: one short run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/spike.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/client.py`, which the command used
- `files/catcher.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/catcher.py`, which the command used
