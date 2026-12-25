---
type: eval
title: 'Eval: mlflow-tracing'
description: 'Definition of done for mlflow-tracing: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T06:43:42+00:00'
slug: mlflow-tracing
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 12a29343f4e98ac3ec7e91103cc09e1a99de8987408be5c5c828367c5d1678bf
  at: '2026-11-30T06:43:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the MLflow jobspec runs MLflow 3 on orangepi4a with the mlflow-oidc-auth app, two providers (the lab provider for browser sign-in and the identity-token issuer for workload bearers), OIDC_SCOPE 'openid email groups', a Postgres backend URI and a Postgres OIDC_USERS_DB_URI (database mlflow_auth) templated from Vault, SECRET_KEY templated from Vault, artifacts in the mlflow SeaweedFS bucket and a Nomad check on /health; database.tf declares the mlflow and mlflow_auth databases, storage.tf the mlflow bucket, the GCS backup copies it, and HAProxy routes mlflow.lab.orangecluster.nl to it
  Fails when: the jobspec starts MLflow without --app-name oidc-auth, runs on another node, lacks either provider's issuer, asks for a scope Vault does not advertise (profile), leaves OIDC_USERS_DB_URI unset or on SQLite, leaves SECRET_KEY unset, puts a literal password or key in the jobspec, checks a path other than /health, or a database, the bucket, the backup entry or the HAProxy host rule is missing
- r2: both Terraform roots format and validate with the MLflow database, role, credential, bucket, OIDC client, groups, job and edge route added
  Fails when: terraform fmt -check or scripts/tf_validate.sh fails
- r3: the whole CLI suite passes, the new how-to's skeleton check included
  Fails when: any test in cli/tests fails
- r4: the knowledge bundle and docs indexes are consistent with the new how-to, decision record and component page, and the summary still matches
  Fails when: kmctl check reports an error
- r5 (judgment): after applying both roots from checked plans, MLflow runs and is closed to strangers: each plan before apply lists only the MLflow additions and the in-place changes named in the plan plus the always-run firewall rules; /health answers 200; an unauthenticated GET of https://mlflow.lab.orangecluster.nl/ and an unauthenticated POST to /v1/traces both get 401; the operator signs in through Vault and sees a trace an SDK client sent with a plugin access token
  Fails when: a plan lists an unrelated change or a destroy, /health does not answer, either unauthenticated request gets anything but 401, sign-in through Vault fails, or the SDK trace does not show in the UI
