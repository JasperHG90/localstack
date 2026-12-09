---
type: spike
title: Spike openobserve-enterprise/2
description: without a license key, does OpenObserve Enterprise v1.2.0 serve SSO (Dex) login and custom RBAC roles, or answer 403 "not included in your license"?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:34:01+00:00'
slug: openobserve-enterprise
n: 2
outcome_written: true
---

# Spike openobserve-enterprise/2

without a license key, does OpenObserve Enterprise v1.2.0 serve SSO (Dex) login and custom RBAC roles, or answer 403 "not included in your license"?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent/unlicensed_features.py
```

## Outcome

With no `O2_LICENSE_KEY`, `GET /api/license` reports `key: null`, a 50 GB/day limit and `search_allowed: true`. Nothing answered "not included in your license", and that string never showed up in the logs. With `O2_DEX_ENABLED` set, `/config` reports `sso_enabled: true` and `/config/dex_login` returns a Dex authorize URL. The custom roles API worked: role `tracereader` got `traces:default` AllowGet and `stream:_all_default` AllowList, and a user bound to it found the span through `_search?type=traces`. That user, and a built-in `viewer` user, got 403 on DELETE stream, POST users and PUT role. Both could still ingest OTLP (200). The summary line printing "20/19" is a counting slip in the script and does not change the result: every check passed.
Two limits on the result. RBAC needs a separate OpenFGA server: with `O2_OPENFGA_ENABLED` and none running, the process panics on start. SSO goes only through Dex (`O2_DEX_*`, no native OIDC settings), so a real sign-in was not tried here (risk 3). Phone-home seen: a telemetry "track event" at start (default `https://e1.zinclabs.dev`), plus fetches from raw.githubusercontent.com/openobserve/sdr_patterns.
This rules out a license 403 on SSO or custom roles and settles risk 2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/unlicensed_features.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent/unlicensed_features.py`, which the command used
