---
type: spike
title: Spike no-inline-config-docs/1
description: Does Terraform's jsonencode(jsondecode())/yamlencode(yamldecode()) round-trip keep the meaning of Bifrost's config.json and Hermes's and the registry's YAML?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:20:15+00:00'
slug: no-inline-config-docs
n: 1
outcome_written: true
---

# Spike no-inline-config-docs/1

Does Terraform's jsonencode(jsondecode())/yamlencode(yamldecode()) round-trip keep the meaning of Bifrost's config.json and Hermes's and the registry's YAML?

The command exited 0:

```
uv run --directory cli python /tmp/claude-1000/s/982613833943/scratchpad/spike/roundtrip.py "$PWD"
```

## Outcome

Exit 0. Each body was cut from the jobspec at HEAD, Terraform `${var}` placeholders filled with sample values and `$${` turned into `${` (what `templatefile` does), then round-tripped through `terraform console`. Python decodes the original and the round-trip to equal values for Bifrost's `config.json`, Hermes's `config.yaml` and `plugin.yaml`, and the registry's `config.yml`. `${GITHUB_PERSONAL_ACCESS_TOKEN}` survives, and the registry's `version` stays the bare number `0.1`. Settles R1 for files with no consul-template action. It does not cover files whose consul-template actions quote their arguments: the encoder escapes those quotes, which is why the plan loads those verbatim behind a decode precondition.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/roundtrip.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/roundtrip.py`, which the command used
