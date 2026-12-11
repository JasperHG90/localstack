---
type: spike
title: Spike bifrost-local-provider/4
description: Does Bifrost's virtual-key API return provider_configs sorted by byte order, so a lowercase `local` sits between gemini and ollama?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:16:03+00:00'
slug: bifrost-local-provider
n: 4
outcome_written: false
---

# Spike bifrost-local-provider/4

Does Bifrost's virtual-key API return provider_configs sorted by byte order, so a lowercase `local` sits between gemini and ollama?

The command exited 0:

```
U=$(vault kv get -mount=secret -field=username default/bifrost/credentials) && P=$(vault kv get -mount=secret -field=password default/bifrost/credentials) && curl -fsS -u "$U:$P" http://192.168.2.50:8080/api/governance/virtual-keys | jq -e '[.virtual_keys[] | [.provider_configs[].provider]] | (map(select(length > 1)) | length) as $multi | {multi_provider_keys: $multi, all_byte_sorted: all(. == sort), keys_naming_Local: map(select(index("Local") != null)) | length}'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
