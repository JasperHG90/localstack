---
type: spike
title: Spike openobserve-model-provider/3
description: can OpenObserve Enterprise (production digest) authenticate to OpenFGA v1.23.0 (production digest) run with OPENFGA_AUTHN_METHOD=preshared, so ZO_SSRF_ALLOW_LOOPBACK does not leave OpenFGA's loopback API open to OpenObserve users?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:20:03+00:00'
slug: openobserve-model-provider
n: 3
outcome_written: true
---

# Spike openobserve-model-provider/3

can OpenObserve Enterprise (production digest) authenticate to OpenFGA v1.23.0 (production digest) run with OPENFGA_AUTHN_METHOD=preshared, so ZO_SSRF_ALLOW_LOOPBACK does not leave OpenFGA's loopback API open to OpenObserve users?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/fga_spike.sh
```

## Outcome

OpenFGA v1.23.0 (production digest) and OpenObserve Enterprise (production digest) ran in one network namespace, as with host networking on orangepi4a. OpenFGA had `OPENFGA_AUTHN_METHOD=preshared`.

- Without a token, OpenObserve gets 401 `bearer_token_missing` from OpenFGA and panics at start.
- With `O2_OPENFGA_AUTH_METHOD=api_token` and `O2_OPENFGA_API_TOKEN=<key>`, OpenObserve starts and its API answers (GET /api/default/providers 200). Both env names are in the binary's config strings.
- With the key, OpenFGA's `/stores` answers 401 without it and 200 with it. `/healthz` answers 200 without a key, so the Consul check on the node keeps working.

This settles the plan-review finding p1, which said `ZO_SSRF_ALLOW_LOOPBACK` would expose OpenFGA's keyless loopback API. OpenFGA takes a preshared key from Vault, and OpenObserve sends it. `ZO_SSRF_ALLOW_LOOPBACK` stays the way to reach the forwarder. The spike did not measure the live cutover. Terraform updates OpenFGA before OpenObserve, because `nomad_job.openobserve` depends on `nomad_job.openfga`, so OpenObserve's authz checks may fail for up to a minute between the two restarts.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/fga_spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/fga_spike.sh`, which the command used
