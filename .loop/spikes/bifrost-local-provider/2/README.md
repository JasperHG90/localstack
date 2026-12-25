---
type: spike
title: Spike bifrost-local-provider/2
description: What are the exact allowed_requests key names at Bifrost v2.7.0, and does an omitted key mean false?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:47+00:00'
slug: bifrost-local-provider
n: 2
outcome_written: true
---

# Spike bifrost-local-provider/2

What are the exact allowed_requests key names at Bifrost v2.7.0, and does an omitted key mean false?

The command exited 0:

```
B=/tmp/claude-1000/s/982613833943/scratchpad/src/bifrost; cd $B && git describe --tags && sed -n '/^type AllowedRequests struct/,/^}/p' core/schemas/provider.go | grep -o 'json:"[a-z_]*"' | tr '\n' ' ' && echo && ! grep -n 'func (ar \*AllowedRequests) UnmarshalJSON\|func (ar AllowedRequests) UnmarshalJSON' -r core/schemas/ && sed -n 478,482p core/schemas/provider.go
```

## Outcome

`AllowedRequests` at transports/v2.7.0 is a struct of plain bools with no custom UnmarshalJSON, so a key left out of config.json is false. Only a nil `allowed_requests` allows everything. The key for retrieving one model is `model_retrieve`, not `retrieve_model`; `decisions` and `live` are spelled as the operator listed. Every other name the operator gave matches a field.

Settles the risk: config.json names the 13 ON keys as true and the operator's OFF keys as false; every key it leaves out is off.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
