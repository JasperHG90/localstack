---
type: plan
title: 'Plan: mlflow-bifrost'
description: Route MLflow's server-side LLM calls (judges, Detect Issues) through Bifrost with an MLflow-only virtual key limited to Ollama models, all wired from Terraform.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:15:35+00:00'
slug: mlflow-bifrost
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-bifrost

Relayed from: none

## Intent

MLflow's UI runs LLM work on the server: "Detect Issues" and the judges
call a model the operator picks. Today they have no provider configured,
and the operator wants them to go through Bifrost, set up from Terraform
rather than by pasting a key into MLflow's UI.

Operator decisions (2026-11-30): the call goes to Bifrost, configured from
Terraform; the Bifrost virtual key allows Ollama models only.

Shape, all in `deployments/applications/`:

- `bifrost_virtual_key.mlflow` in `services.tf`, one provider config:
  `ollama`, `allowed_models = ["*"]` (operator: Ollama models only).
- Its value in Vault KV under `default/mlflow/` (`secrets.tf`), templated
  into the MLflow job (`deployments/applications/services/mlflow.hcl`) as `OPENAI_API_KEY`, with
  `OPENAI_BASE_URL=http://192.168.2.50:8080/v1`. Judges then take
  `openai:/ollama/<model>` as free text and reach Bifrost directly
  (spike:mlflow-bifrost/1).
- A Bifrost routing rule in `deployments/applications/services/bifrost.hcl`: requests on the `mlflow`
  key for model `gpt-5-mini` go to `ollama` / `deepseek-v4.1-flash`
  (operator, 2026-11-30: Detect Issues from the UI). The Detect Issues
  dialog lists only OpenAI catalog names (spike:mlflow-bifrost/1), and
  `gpt-5-mini` is one of them, so picking it there lands on DeepSeek.
  The rule's priority is 9. Lower numbers run first, so it must sit below
  the passthrough rule's 10 (spike:mlflow-bifrost/5), and above 3: four
  rules made by hand in Bifrost's live Postgres store hold priorities 0 to 3
  (`.okf/components/bifrost.md`), and a config rule that reuses a priority
  stops Bifrost at boot. Editing `bifrost.hcl` re-registers the Bifrost job
  and replaces `null_resource.bifrost_ready`, so every Bifrost client (Hermes,
  OpenViking, kmctl CI, the router) loses it for the restart.

No AI Gateway endpoint: Terraform can create one (spike:mlflow-bifrost/3),
but behind mlflow-oidc-auth the Detect Issues job calls the gateway with no
credential and gets 401, so it would show in the dialog and fail. No key is
stored in MLflow's database.

It worked when, after apply, a judge on `openai:/ollama/deepseek-v4.1-flash`
and a Detect Issues run on `gpt-5-mini` both return results, Bifrost logs
both under the `mlflow` key on Ollama, and a non-Ollama model on that key is
refused.

## Problems

- P1: MLflow's server-side LLM features have no model provider, and the only in-UI way to add one stores a key in MLflow's database under a public default passphrase.

## Goals

- G1: MLflow's judges and issue detection call Ollama models through Bifrost with their own key, configured entirely from Terraform.

## Outcomes

### O1: MLflow calls Bifrost with its own Ollama-only virtual key from Vault
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services/mlflow.hcl`, `deployments/applications/services/bifrost.hcl`, `cli/tests/test_mlflow_tracing.py`, `docs/how-to/send-traces-to-mlflow.md`, `.okf/components/mlflow.md`, `.okf/components/bifrost.md`
- checked by: tests in `cli/tests/test_mlflow_tracing.py` that the key is Ollama-only and the job templates `OPENAI_API_KEY` from Vault with `OPENAI_BASE_URL` at Bifrost, and after apply a UI-started judge run on an `ollama/...` model
- seen by: operator

## Could invalidate this plan

- R1: MLflow's server-side judge and Detect Issues calls might ignore `OPENAI_BASE_URL`/`OPENAI_API_KEY` or mangle `ollama/<model>`. Settled by spike:mlflow-bifrost/1: both env names work and the model string reaches the upstream unchanged.
- R2: Bifrost v2.7.0 might refuse `gpt-5-mini` on an Ollama-only key before a routing rule rewrites it, or the rule might not match on key plus model. Settled by spike:mlflow-bifrost/5: a global rule `virtual_key_name == "mlflow" && model == "gpt-5-mini"` at a priority below the passthrough's 10 sends both `gpt-5-mini` and `openai/gpt-5-mini` to ollama/deepseek-v4.1-flash before governance runs, with no openai provider configured, while `gemini/...` on that key gets 403 `provider_blocked`.
