---
type: eval
title: 'Eval: dash-mlflow-tile'
description: 'Definition of done for dash-mlflow-tile: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:49:11+00:00'
slug: dash-mlflow-tile
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: 88cdc98c2a12e671112ad5cdcd541e72567f3a11bbb30a7339f91e6f8b1a2603
  at: '2026-12-05T19:49:11+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: tiles.json parses and its agentic group lists bifrost, hermes, openviking, ov-dash, mlflow, with mlflow pointing at job mlflow on orangepi4a, fe https://mlflow.lab.orangecluster.nl, and a connect block whose address is https://mlflow.lab.orangecluster.nl
  Fails when: test_tiles.py fails, or the mlflow tile is missing, in another group, has another job, node or url, or lacks connect
- r2 (judgment): the applications root was applied from a saved plan that changed only nomad_job.dash, and the live dash shows the mlflow tile
  Fails when: the plan held any other change, or the dash does not show an mlflow tile after the apply
- r3 (judgment): the mlflow connect block says how to authenticate (plugin access token as basic auth with the email as username, or a vault-workload identity token as a bearer) and its example uses placeholders, never a credential value
  Fails when: auth is missing or wrong against docs/how-to/send-traces-to-mlflow.md, or the example holds a real token
