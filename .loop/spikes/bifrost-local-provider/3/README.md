---
type: spike
title: Spike bifrost-local-provider/3
description: Does the Bifrost job's Vault policy already cover default/bifrost/olmx-local, and does that secret hold an API_KEY field?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:59+00:00'
slug: bifrost-local-provider
n: 3
outcome_written: true
---

# Spike bifrost-local-provider/3

Does the Bifrost job's Vault policy already cover default/bifrost/olmx-local, and does that secret hold an API_KEY field?

The command exited 0:

```
grep -n 'secret/data/.*nomad_job_id' bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2 && vault kv get -mount=secret -format=json default/bifrost/olmx-local | jq -e -c '.data.data | keys | index("API_KEY") != null'
```

## Outcome

The shared nomad-workloads policy grants read on `secret/data/<namespace>/<job_id>/*`, which for the bifrost job in `default` is `secret/data/default/bifrost/*`, so `default/bifrost/olmx-local` is already readable. The secret exists and has an `API_KEY` field (only the field name was checked; the value was not read out).

Settles the risk: no policy change and no Terraform-managed secret. The template reads the path literally, as it does the ollama and gemini keys.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
