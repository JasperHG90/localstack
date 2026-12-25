---
type: spike
title: Spike mlflow-bifrost/1
description: do MLflow 3.18 judges and Detect Issues (openai:/ model, ghcr.io/jasperhg90/mlflow:v3.18.0-1) read OPENAI_BASE_URL/OPENAI_API_BASE and OPENAI_API_KEY from the server env and send an ollama/<model> name with a colon unchanged?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:20:30+00:00'
slug: mlflow-bifrost
n: 1
outcome_written: true
---

# Spike mlflow-bifrost/1

do MLflow 3.18 judges and Detect Issues (openai:/ model, ghcr.io/jasperhg90/mlflow:v3.18.0-1) read OPENAI_BASE_URL/OPENAI_API_BASE and OPENAI_API_KEY from the server env and send an ollama/<model> name with a colon unchanged?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb1/spike.sh
```

## Outcome

In `ghcr.io/jasperhg90/mlflow:v3.18.0-1` (no litellm, no openai SDK, so MLflow's own gateway adapter makes the call), a fake upstream saw all three calls on `/v1/chat/completions` with `Authorization: Bearer dummy` and the model name unchanged. They were: `make_judge` with `openai:/ollama/deepseek-v4.1-flash` under `OPENAI_BASE_URL`, the same judge with `openai:/ollama/gemma4:31b` under `OPENAI_API_BASE`, and a Detect Issues POST to `/ajax-api/3.0/mlflow/issues/invoke` (provider `openai`, model `ollama/gemma4:31b`, no secret_id) run as a server job (2 calls).
This rules out env-var and model-name problems. Both base-URL names work (`OPENAI_API_BASE` wins when both are set, per `metrics/genai/model_utils.py`), and URI parsing splits only on the first `:/`, so `/` and `:` survive.
It settles R1 for the backend. Limit, from the JS bundle and `get_models('openai')`, not this run: the Detect Issues dialog has no free-text model field. Under OpenAI it lists 142 catalog models, none containing `ollama` or `/`, plus AI Gateway endpoints. So the UI can start Detect Issues on an `ollama/...` model only through a Gateway endpoint (or a direct API call). The judge form takes free text.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb1/spike.sh`, which the command used
