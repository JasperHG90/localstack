---
type: spike
title: Spike mlflow-bifrost/5
description: on Bifrost 2.7.0, with an Ollama upstream whose model list lacks gpt-5-mini, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, while other non-Ollama models on that key stay refused?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T12:14:09+00:00'
slug: mlflow-bifrost
n: 5
outcome_written: true
---

# Spike mlflow-bifrost/5

on Bifrost 2.7.0, with an Ollama upstream whose model list lacks gpt-5-mini, does a global routing rule virtual_key_name == "mlflow" && model == "gpt-5-mini" (ahead of the passthrough) send gpt-5-mini and openai/gpt-5-mini on an Ollama-only virtual key to ollama/deepseek-v4.1-flash, while other non-Ollama models on that key stay refused?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh
```

## Outcome

Yes, on Bifrost 2.7.0 in local docker (sqlite store, auth on, `enforce_auth_on_inference`, fake upstream whose `/v1/models` lists only `deepseek-v4.1-flash` and `gemma4:31b`). A global rule `virtual_key_name == "mlflow" && model == "gpt-5-mini"` at priority 9, ahead of the `not-router-passthrough` rule at 10, sent both `gpt-5-mini` and `openai/gpt-5-mini` on the Ollama-only `mlflow` key to the upstream as `deepseek-v4.1-flash` on the ollama key (200, `routing_info` provider `ollama`, `requested_model` `gpt-5-mini`). It made no openai call, and governance did not refuse it. `model` is the bare name: the `openai/` prefix goes to the `provider` variable.
The rule runs before provider resolution and governance, so no `openai` provider is needed. Results were the same with one (variant B) and without one (variant A, as in bifrost.hcl). A bare `gpt-4o-mini` with no rule gets 400 "could not auto resolve a provider".
On the same key, `gemini/gemini-2.5-flash` got 403 `provider_blocked`, and so did `openai/gpt-4o-mini` once an openai provider existed (400 "provider openai: not found" without one). `ollama/deepseek-v4.1-flash` passed straight through. This settles R2.
Priority matters: lower numbers run first. A rule numbered above 10 never fires, because the passthrough matches the mlflow key first.
Limits: fake upstream, sqlite in place of Postgres, the key made over the admin API in place of Terraform, rules loaded from config.json, and non-streaming chat only.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb4/spike.sh`, which the command used
