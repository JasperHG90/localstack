---
type: spike
title: Spike bifrost-local-provider/3
description: Does the Bifrost job's Vault policy already cover default/bifrost/olmx-local, and does that secret hold an API_KEY field?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:50+00:00'
slug: bifrost-local-provider
n: 3
outcome_written: false
---

# Spike bifrost-local-provider/3

Does the Bifrost job's Vault policy already cover default/bifrost/olmx-local, and does that secret hold an API_KEY field?

The command exited 0:

```
grep -n 'secret/data/.*nomad_job_id' bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2 && vault kv get -mount=secret -format=json default/bifrost/olmx-local | jq -e -c '.data.data | keys | index("API_KEY") != null'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
