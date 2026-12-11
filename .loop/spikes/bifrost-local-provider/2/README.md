---
type: spike
title: Spike bifrost-local-provider/2
description: What are the exact allowed_requests key names at Bifrost v2.7.0, and does an omitted key mean false?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:39+00:00'
slug: bifrost-local-provider
n: 2
outcome_written: false
---

# Spike bifrost-local-provider/2

What are the exact allowed_requests key names at Bifrost v2.7.0, and does an omitted key mean false?

The command exited 0:

```
B=/tmp/claude-1000/s/982613833943/scratchpad/src/bifrost; cd $B && git describe --tags && sed -n '/^type AllowedRequests struct/,/^}/p' core/schemas/provider.go | grep -o 'json:"[a-z_]*"' | tr '\n' ' ' && echo && ! grep -n 'func (ar \*AllowedRequests) UnmarshalJSON\|func (ar AllowedRequests) UnmarshalJSON' -r core/schemas/ && sed -n 478,482p core/schemas/provider.go
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
