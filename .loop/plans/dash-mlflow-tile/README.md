---
type: plan
title: 'Plan: dash-mlflow-tile'
description: Add an MLflow tile to the dash, pin it in the tile test, and apply the applications root so the dash shows it.
slug: dash-mlflow-tile
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:44:24+00:00'
---

# dash-mlflow-tile

Relayed from: none

## Intent

MLflow runs as `nomad_job.mlflow` on `orangepi4a` behind
`https://mlflow.lab.orangecluster.nl`, but
`https://dash.lab.orangecluster.nl` has no tile for it. This ticket adds one
to the `agentic` group in `deployments/applications/services/dash/tiles.json`,
after `ov-dash`: key and name `mlflow`, job `mlflow` on `orangepi4a`, `fe` at
`https://mlflow.lab.orangecluster.nl`, and a `connect` block for its REST API
and OTLP traces at `/v1/traces`: address `https://mlflow.lab.orangecluster.nl`,
auth by a plugin access token from the Tokens tab sent as basic auth with the
email address as username (or a `vault-workload` identity token as a bearer),
and an example with placeholders, never a credential, as
`docs/how-to/send-traces-to-mlflow.md` shows. `docs/reference/dash.md` asks
for both blocks on a service with a UI and an API. This follows
`docs/how-to/change-a-dash-tile.md`. `EXPECTED_TILES` in
`deployments/applications/services/dash/backend/tests/test_tiles.py` gains it.
Then the applications root is applied from a saved plan holding only
`nomad_job.dash`.

Outcome: the dash shows an `mlflow` tile with MLflow's job status, an open
button and how to call its API.

## Problems

- P1: The dash has no tile for MLflow, so its status and link are missing.

## Goals

- G1: Every web service the lab runs shows on the dash.

## Outcomes

### O1: tiles.json has an mlflow tile with fe and connect, and the tile test pins it
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/dash/tiles.json`, `deployments/applications/services/dash/backend/tests/test_tiles.py`
- checked by: `uv run --directory deployments/applications/services/dash/backend pytest tests/test_tiles.py -q`
- seen by: nobody

### O2: The applications root is applied and the dash shows the tile
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services/dash/tiles.json`
- checked by: the dash status API lists an mlflow tile after apply
- seen by: operator

## Could invalidate this plan

- none
