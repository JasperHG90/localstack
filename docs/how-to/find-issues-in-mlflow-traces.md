---
description: "Run MLflow's Detect Issues and judges on your traces, with the model calls going through Bifrost to Ollama."
stale_after: 2027-02-28
sources:
  - resource: deployments/applications/services/mlflow.hcl
  - resource: deployments/applications/services/bifrost.hcl
  - resource: deployments/applications/services.tf
---

# How to find issues in MLflow traces

## Introduction

MLflow can read your traces with a model and report what went wrong:
Detect Issues groups failures across an experiment, and a judge scores
each trace against your own criteria. On this cluster both call Ollama
models through Bifrost with MLflow's own key, so you enter no API key.
Use this once an experiment has traces in it.

## Prerequisites

- An experiment with traces in it. See
  [How to send traces to MLflow](send-traces-to-mlflow.md).
- A sign-in to `https://mlflow.lab.orangecluster.nl` through Vault. See
  [Human login to Vault](../reference/vault-human-auth.md).

## Directions

### Step 1: Open the experiment's traces

Open **Experiments**, pick the experiment, and open its **Traces** tab. The
traces you sent are listed there.

### Step 2: Run Detect Issues on gpt-5-mini

Click **Detect Issues**. Under **Model**, choose **OpenAI**, then
`gpt-5-mini`, and click **Run Analysis**. Bifrost sends `gpt-5-mini` on
MLflow's key to `ollama/deepseek-v4.1-flash`, so the run uses DeepSeek on
Ollama. Any other model in that list is refused, because MLflow's key
reaches Ollama models only. When the run finishes, the issues it found
are listed on the experiment.

### Step 3: Add a judge with an Ollama model

Create a judge (scorer) on the experiment and, for its model, type
`openai:/ollama/<model>`, for example `openai:/ollama/deepseek-v4.1-flash`.
Run it on the traces. Each trace gets a score and the judge's reasoning.
MLflow's key takes only `ollama/<model>` names, plus `gpt-5-mini`,
which Bifrost sends to DeepSeek. Any other model is refused.

## Additional resources

- [How to send traces to MLflow](send-traces-to-mlflow.md)
- [Edge routes](../reference/edge-routes.md)
