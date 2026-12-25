---
type: verdict
title: 'Verdict: dash-mlflow-tile plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of dash-mlflow-tile: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T19:46:24+00:00'
slug: dash-mlflow-tile
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan works as written on every point I checked: the dash's Nomad token can read job `mlflow`, only `EXPECTED_TILES` pins the shipped tile list, and the dash job reads `tiles.json` at apply time. One scope gap: the plan gives the tile only `fe`, but MLflow has a documented non-browser interface (REST and OTLP at `/v1/traces`, with three ways to authenticate), and `docs/reference/dash.md` says a service with both a UI and an API gets both on its tile. The plan should either add a `connect` block or say why it leaves one out.

## Checked

- `deployments/applications/services/mlflow.hcl`: the job is `mlflow`, in namespace `default`, constrained to `orangepi4a`, with a Consul service `mlflow` that has a `/health` check. The tile's status can be computed.
- `deployments/infrastructure/machine_roles.tf` `nomad_acl_policy.dash_read`: grants `read-job` and `list-jobs` on namespace `default` and `node read`. That covers `mlflow`, so no infrastructure change is needed.
- `deployments/infrastructure/services/haproxy.hcl`: routes `mlflow.lab.orangecluster.nl` to backend `mlflow` at 192.168.2.29:5050, so the `fe` URL is live.
- Exact tile lists: only `EXPECTED_TILES` and `EXPECTED_GROUPS` in `backend/tests/test_tiles.py` pin the shipped config. `test_main.py` uses its own fixtures. `docs/reference/dash.md` and the how-to do not list tiles.
- `services.tf` folds `tiles.json` into `nomad_job.dash` through `jsondecode`/`jsonencode`, so changing only `tiles.json` changes only `nomad_job.dash`. That matches the eval's r2.
- The plan's 2.0 facts (P1, G1, O1 support, O2 behaviour that needs O1) match the prose.

## Findings

- p1 (missing): the tile gets `fe` only. `docs/reference/dash.md` says a tile panel exists to show how to reach a service without a browser, and that a service with both a UI and an API gets both ("which is the point"). MLflow's main machine-facing use is sending traces and calling the REST API with a Vault-issued credential (`docs/how-to/send-traces-to-mlflow.md`, the `mlflow.hcl` header). An `fe`-only tile goes against the documented tile contract and ships a panel with no API instructions. Revise the plan to add a `connect` block (protocol, address `https://mlflow.lab.orangecluster.nl`, auth method, an example with a placeholder and no credential), pin it in the test row, or record why it is left out.
