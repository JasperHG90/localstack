---
description: "Run MLflow's Detect Issues and judges on your traces, with the model calls going through Bifrost to Ollama."
stale_after: 2027-02-28
sources:
  - resource: deployments/applications/services/mlflow.hcl
  - resource: deployments/applications/services/bifrost.hcl
  - resource: deployments/applications/services.tf
  - resource: scripts/mlflow_gateway_endpoint.sh
---

# How to find issues in MLflow traces

## Introduction

MLflow can read your traces with a model and report what went wrong:
Detect Issues groups failures across an experiment, and a judge scores
each trace against your own criteria. On this cluster both run on the AI
Gateway endpoint `bifrost`, which calls Ollama models through Bifrost with
MLflow's own key, so you enter no API key. Use this once an experiment has
traces in it.

## Prerequisites

- An experiment with traces in it. See
  [How to send traces to MLflow](send-traces-to-mlflow.md).
- A sign-in to `https://mlflow.lab.orangecluster.nl` through Vault. See
  [Human login to Vault](../reference/vault-human-auth.md).

## Directions

### Step 1: Open the experiment's traces

Open **Experiments**, pick the experiment, and open its **Traces** tab. The
traces you sent are listed there.

### Step 2: Run Detect Issues on the bifrost endpoint

Click **Detect Issues**. Under **Model**, choose the gateway endpoint
`bifrost` and click **Run Analysis**. The run uses
`ollama/deepseek-v4.1-flash`. When it finishes, the issues it found are
listed on the experiment.

### Step 3: Add a judge on the bifrost endpoint

Create a judge (scorer) on the experiment and pick the endpoint `bifrost`
as its model. Run it on the traces. Each trace gets a score and the judge's
reasoning.

## Additional resources

- [How to send traces to MLflow](send-traces-to-mlflow.md)
- [Edge routes](../reference/edge-routes.md)
