---
type: spike
title: Spike bifrost-local-provider/4
description: Does Bifrost's virtual-key API return provider_configs sorted by byte order, so a lowercase `local` sits between gemini and ollama?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:16:09+00:00'
slug: bifrost-local-provider
n: 4
outcome_written: true
---

# Spike bifrost-local-provider/4

Does Bifrost's virtual-key API return provider_configs sorted by byte order, so a lowercase `local` sits between gemini and ollama?

The command exited 0:

```
U=$(vault kv get -mount=secret -field=username default/bifrost/credentials) && P=$(vault kv get -mount=secret -field=password default/bifrost/credentials) && curl -fsS -u "$U:$P" http://192.168.2.50:8080/api/governance/virtual-keys | jq -e '[.virtual_keys[] | [.provider_configs[].provider]] | (map(select(length > 1)) | length) as $multi | {multi_provider_keys: $multi, all_byte_sorted: all(. == sort), keys_naming_Local: map(select(index("Local") != null)) | length}'
```

## Outcome

All five live virtual keys with more than one provider return `provider_configs` in byte order (an uppercase `Local` sorts before `gemini`). A lowercase `local` therefore sorts between `gemini` and `ollama`, which is where the Terraform lists must put it to pass the provider's post-apply consistency check.

Two live virtual keys name the hand-made `Local` provider. Neither is managed by Terraform. They keep pointing at `Local`, not `local`, so the operator must move them by hand when the manual entry is removed.

Settles the ordering risk. The two hand-made keys are reported to the operator, not fixed here.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
