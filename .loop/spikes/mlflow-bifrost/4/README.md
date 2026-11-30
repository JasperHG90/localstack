---
type: spike
title: Spike mlflow-bifrost/4
description: on Bifrost 2.7.0, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (priority ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, instead of governance refusing it, while other non-Ollama models on that key stay refused?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T12:14:10+00:00'
slug: mlflow-bifrost
n: 4
outcome_written: true
---

# Spike mlflow-bifrost/4

on Bifrost 2.7.0, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (priority ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, instead of governance refusing it, while other non-Ollama models on that key stay refused?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh
```

## Outcome

Same result as spike:mlflow-bifrost/5 (exit 0), but the fake upstream listed `gpt-5-mini` and `gpt-4o-mini` among the Ollama models, so a governance or catalog check on the requested model before routing would have passed anyway. That made this run too weak to settle R2. Cite /5, where the fake lists only Ollama names. Also in this run: bare `gpt-4o-mini` went to the Ollama upstream because the fake listed it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh`, which the command used
