---
type: verdict
title: 'Verdict: mlflow-bifrost plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-bifrost: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T12:17:33+00:00'
slug: mlflow-bifrost
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 1 shows the env key path works for judges and for a Detect Issues job. Spike 5 shows Bifrost 2.7.0 rewrites `gpt-5-mini` and `openai/gpt-5-mini` on an Ollama-only key before governance runs. The UI bundle and MLflow's job code confirm the rest. Two things must change before building. The rule's priority must stay clear of the four hand-made rules at 0 to 3 in the live store, or Bifrost will not boot (p1). Eval r5 also forbids the `bifrost_ready` replacement that this change always causes (p2). Both are revisions, not a rethink.

## Checked

- R1 against spike 1 (README, stdout, script). The fake upstream saw the judge calls under both `OPENAI_BASE_URL` and `OPENAI_API_BASE`, plus two Detect Issues job calls, each with the env key and the model name unchanged. Settled.
- R2 against spike 5. The rule at 9 sent both model spellings to ollama/deepseek-v4.1-flash, `gemini/...` got 403 `provider_blocked`, and the fake listed only Ollama names (spike 4 was weaker, as its README says). Settled for the fake upstream.
- Detect Issues dialog, in the image's JS bundle (chunk 7182). In direct mode it posts `secret_id` only when a secret exists (`X[0]`). Otherwise it sends none and asks for a key only when the server answers "No API key available". With the env key set, the dialog runs without storing a key, as the plan says.
- `gpt-5-mini` is in `get_models('openai')` (142 entries) and in the bundle. The judge adapter (`genai/judges/adapters`) does not branch on the model name, so `gpt-5-mini` gets the same chat-completions request as `ollama/...`.
- Jobs behind oidc-auth. `mlflow/server/jobs/__init__.py` `use_backend_store_for_tracking` points jobs at the backend store and serves proxied artifacts from `--artifacts-destination` directly. So with a direct provider, a job makes no HTTP call to the server that oidc-auth could refuse. Spike 3's 401 came only from the gateway call. All seven job types (scorer jobs included) use this path and inherit the server env, which answers whether a UI-started judge also gets the env key.
- Vault. The mlflow job already reads `default/mlflow/db` and `default/mlflow/config`, so a new path under `default/mlflow/` is readable.
- Bifrost config.json and the store. The router's tier rules were added through config.json to the existing Postgres store and work, so a new rule there reaches the store. Deletions do not, which does not matter here.
- Ordering. New virtual keys depend on `null_resource.bifrost_ready`, as hermes, openviking, router and kmctl_ci already do. The gate re-polls `/health` after the re-registration, so the new key waits for Bifrost.
- Facts against prose. There is one behaviour outcome, O1. It fixes P1, needs nothing, and its touches cover services.tf, secrets.tf, both jobspecs, the test, the how-to and the two component pages the prose changes. They match.

## Findings

- p1: the rule priority can clash with the hand-made store rules at 0 to 3 and stop Bifrost at boot. The plan and r1 allow 0 to 9 and should allow only 4 to 9.
- p2: r5 counts the always-present `bifrost_ready` replacement as a failure.

## Notes

Not findings, and the build will answer them. Spikes 1 and 5 used fake upstreams. MLflow's issue pipeline sends tools and a JSON-schema `response_format`, and only the r5 run shows whether the real deepseek-v4.1-flash, through Bifrost's ollama provider, handles them. If it does not, r5 will fail plainly and the fix is a different target model. The server's `OPENAI_API_KEY` affects nothing else in the server: autolog runs on the client, and no gateway endpoint is configured.
