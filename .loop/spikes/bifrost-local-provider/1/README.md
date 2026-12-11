---
type: spike
title: Spike bifrost-local-provider/1
description: Can config.json create a custom provider named "Local" (capital L) at Bifrost v2.7.0, and are model prefixes case-sensitive?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:15:35+00:00'
slug: bifrost-local-provider
n: 1
outcome_written: true
---

# Spike bifrost-local-provider/1

Can config.json create a custom provider named "Local" (capital L) at Bifrost v2.7.0, and are model prefixes case-sensitive?

The command exited 0:

```
B=/tmp/claude-1000/s/982613833943/scratchpad/src/bifrost; cd $B && git describe --tags && grep -n 'ModelProvider(strings.ToLower(providerName))' transports/bifrost-http/lib/config.go && sed -n 101,118p core/schemas/utils.go && grep -n 'Name .*uniqueIndex' framework/configstore/tables/provider.go
```

## Outcome

At transports/v2.7.0 every config.json provider name is lowercased before it is merged with the store (config.go lines 2068, 2144, 2189), so a "Local" key in config.json becomes the provider `local`. Model-prefix lookup (`IsKnownProvider`) is an exact, case-sensitive map lookup, and the providers table's unique index on `name` is a plain varchar index, case-sensitive in Postgres. So `Local` (made in the UI) and `local` (from config.json) are two separate providers that can coexist.

Settles the risk: config.json cannot reproduce the name `Local`. The plan names the provider `local`, and callers must use `local/<model>`. The hand-made `Local` provider stays in the store until the operator deletes it (split mode never prunes it), so the apply ends with exactly one `local` whether or not the manual entry is removed first.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
