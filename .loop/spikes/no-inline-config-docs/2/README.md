---
type: spike
title: Spike no-inline-config-docs/2
description: Does `nomad job run -output` render a jobspec offline and keep a runtime ${...} and consul-template quotes in a template heredoc?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:20:18+00:00'
slug: no-inline-config-docs
n: 2
outcome_written: true
---

# Spike no-inline-config-docs/2

Does `nomad job run -output` render a jobspec offline and keep a runtime ${...} and consul-template quotes in a template heredoc?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike/nomad_offline.sh
```

## Outcome

Exit 0. With NOMAD_ADDR pointed at a closed port, `nomad job run -output` still renders the jobspec to JSON, so it parses offline. A template heredoc whose body sits at column 0 (as a substituted document will) keeps `${GITHUB_PERSONAL_ACCESS_TOKEN}` for runtime and the quoted `{{ with secret "kv/x" }}` action unchanged in EmbeddedTmpl. Settles R2: the equivalence proof can render the old and new jobspecs offline and compare each template's EmbeddedTmpl after parsing.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/nomad_offline.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/nomad_offline.sh`, which the command used
