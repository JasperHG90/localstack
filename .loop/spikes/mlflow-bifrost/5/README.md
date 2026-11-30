---
type: spike
title: Spike mlflow-bifrost/5
description: on Bifrost 2.7.0, with an Ollama upstream whose model list lacks gpt-5-mini, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, while other non-Ollama models on that key stay refused?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T12:13:51+00:00'
slug: mlflow-bifrost
n: 5
outcome_written: false
---

# Spike mlflow-bifrost/5

on Bifrost 2.7.0, with an Ollama upstream whose model list lacks gpt-5-mini, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, while other non-Ollama models on that key stay refused?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-bifrost 5`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh`, which the command used
