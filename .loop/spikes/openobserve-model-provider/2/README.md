---
type: spike
title: Spike openobserve-model-provider/2
description: in OpenObserve at commit 511456cd (live Enterprise build), can a provider's auth reference a secret or Vault instead of holding a literal api_key?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:14:06+00:00'
slug: openobserve-model-provider
n: 2
outcome_written: true
---

# Spike openobserve-model-provider/2

in OpenObserve at commit 511456cd (live Enterprise build), can a provider's auth reference a secret or Vault instead of holding a literal api_key?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/auth_ref_spike.sh /tmp/claude-1000/s/982613833943/scratchpad/oo/v
```

## Outcome

At commit 511456cd, the build the live Enterprise instance reports, a provider's auth is a literal `api_key` inside `auth_config`. OpenObserve encrypts it at rest with the org's key (AES-256-SIV). `llm_secrets` (the `secret_ref` store) serves remote tasks, scorers, prompt webhooks and workflow triggers, and providers are not among them. OpenObserve's config has no Vault setting at all. So OpenObserve cannot read the key from Vault or through a reference. The closest design: Terraform reads the key from Vault at apply time and the push script hands it to the provider API over a file. It never goes through argv. Settles R2: there is no Vault integration to prefer here.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/auth_ref_spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/auth_ref_spike.sh`, which the command used
