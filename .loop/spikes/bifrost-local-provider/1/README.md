---
type: spike
title: Spike bifrost-local-provider/1
description: Can config.json create a custom provider named "Local" (capital L) at Bifrost v2.7.0, and are model prefixes case-sensitive?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:25+00:00'
slug: bifrost-local-provider
n: 1
outcome_written: false
---

# Spike bifrost-local-provider/1

Can config.json create a custom provider named "Local" (capital L) at Bifrost v2.7.0, and are model prefixes case-sensitive?

The command exited 0:

```
B=/tmp/claude-1000/s/982613833943/scratchpad/src/bifrost; cd $B && git describe --tags && grep -n 'ModelProvider(strings.ToLower(providerName))' transports/bifrost-http/lib/config.go && sed -n 101,118p core/schemas/utils.go && grep -n 'Name .*uniqueIndex' framework/configstore/tables/provider.go
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
