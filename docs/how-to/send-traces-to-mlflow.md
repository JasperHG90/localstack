---
description: "Send LLM traces from a Python app to MLflow with a personal access token, and read them in the MLflow UI."
stale_after: 2027-02-28
sources:
  - resource: deployments/applications/services/mlflow.hcl
  - resource: deployments/infrastructure/oidc.tf
---

# How to send traces to MLflow

## Introduction

Send the LLM calls a Python app makes to MLflow as traces, and read them at
`https://mlflow.lab.orangecluster.nl`. The app signs in with an access token
you make once in MLflow, sent as basic auth. Do this when you want to see
the prompts, responses, latency and token counts of an app's model calls.

## Prerequisites

- A Vault login in the `developer` or `admin` group, with a TOTP passcode
  set up. See [How to log in to Vault](log-in-to-vault.md).
- [uv](https://docs.astral.sh/uv/) and a Python app that calls a model
  through the `openai` client.

## Directions

### Step 1: Sign in to MLflow

Open `https://mlflow.lab.orangecluster.nl` and choose **Vault**. Log in at
Vault's page with your username, password and TOTP passcode.

You land on your user page in MLflow, signed in as your email address. A
session lasts eight hours.

### Step 2: Create an access token

On your user page, open the **Tokens** tab
(`https://mlflow.lab.orangecluster.nl/oidc/ui/user/tokens`). Select
**Create token**, and give it a name, such as the app's name, and an expiry
date no more than a year away.

MLflow shows the token once. Copy it now.

### Step 3: Point the app at MLflow

Set three environment variables where the app runs:

```bash
export MLFLOW_TRACKING_URI=https://mlflow.lab.orangecluster.nl
export MLFLOW_TRACKING_USERNAME=<your email address>
export MLFLOW_TRACKING_PASSWORD=<the token from step 2>
```

The username is the email address MLflow shows after you sign in. In a
Nomad job, put the token in Vault and template it into `secrets/`, never in
the job's `env` block, which `nomad job inspect` prints.

### Step 4: Turn on tracing in the app

Add MLflow 3 to the app:

```bash
uv add 'mlflow>=3,<4'
```

Turn on autologging for the `openai` client before the first model call:

```python
import mlflow

mlflow.set_experiment("my-app")
mlflow.openai.autolog()
```

From then on, every call the app makes through the `openai` client goes to
the `my-app` experiment as a trace. MLflow creates the experiment if it does
not exist.

If the app logs `401`, the username or token is wrong, or the token has
expired. Make a new one in step 2.

### Step 5: Read the trace

Run the app so it makes one model call. Open
`https://mlflow.lab.orangecluster.nl`, select the `my-app` experiment and
open its **Traces** tab.

You should see one trace per model call, with its prompt, response, latency
and token counts.

## Additional resources

- [How to trace a GitHub workflow in MLflow](trace-a-github-workflow-in-mlflow.md):
  the same from CI, with a Vault token instead of an access token.
- [How to find issues in MLflow traces](find-issues-in-mlflow-traces.md):
  Detect Issues and judges on the traces you sent.
- [Edge routes](../reference/edge-routes.md): who may reach
  `mlflow.lab.orangecluster.nl`.
- [MLflow tracing documentation](https://mlflow.org/docs/latest/genai/tracing/)
- [MLflow's OpenAI integration](https://mlflow.org/docs/latest/genai/tracing/integrations/listing/openai/)
- [mlflow-oidc-auth](https://github.com/mlflow-oidc/mlflow-oidc-auth), the
  plugin that signs people in.
