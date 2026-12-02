---
type: eval
title: 'Eval: mlflow-kmctl-traces'
description: 'Definition of done for mlflow-kmctl-traces: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T10:27:10+00:00'
slug: mlflow-kmctl-traces
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5-5
  hash: cfe380a46b5009d892724807f51d08059a6bae9def603453c0e63c37c4eb2fe1
  at: '2026-12-02T10:27:10+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A caller with any_ref = true gets a jwt-github role that matches by glob, binds repository, environment and workflow_ref <repo>/.github/workflows/<file>@refs/*, and binds no ref; every other caller keeps the string role with all four claims.
  Fails when: an any_ref role is not glob, binds ref, or misses repository, environment or the @refs/* workflow_ref; or a caller without any_ref is glob or drops a claim
- r2: A caller with mlflow_user gets a Vault policy whose only path is read on identity/oidc/token/ci-mlflow-<key>, attached to its role; a caller without mlflow_user gets no such policy.
  Fails when: the policy has another path or capability, is missing from the mlflow_user caller's token_policies, or is attached to a caller without mlflow_user
- r3: Each mlflow_user caller gets the identity-token role ci-mlflow-<key> on the identity-tokens key, with client_id the mlflow audience, ttl 3600, and literal claims {email: <mlflow_user>, groups: [developer]}.
  Fails when: the role's key, client_id, ttl or template differs, or a claim in the template comes from the caller's entity instead of a literal
- r4: The default caller list holds kmctl-knowledge-audit: repository JasperHG90/kmctl, environment lab, workflow knowledge-audit.yml, any_ref true, mlflow_user kmctl-ci@mlflow.lab, and no other caller sets any_ref.
  Fails when: the caller is missing or any of those fields differs, or another default caller sets any_ref
- r5: The new how-tos for tracing a GitHub workflow in MLflow and for calling Bifrost from a GitHub workflow follow the how-to skeleton.
  Fails when: either page is missing or the skeleton test fails on it
- r6 (judgment): docs/reference/github-actions.md describes the any_ref and mlflow_user fields and the kmctl caller as a Vault caller, keeps the kmctl-ci Bifrost key's facts, and links both how-tos instead of holding workflow steps.
  Fails when: the reference still has the kmctl YAML steps, still calls kmctl a tailnet-only caller, or misses either field or either link
- r7 (judgment): The MLflow-in-CI how-to's workflow step mints the token within the Vault token's five-minute life, masks it, finds kmctl-audit by name or creates it, writes OTEL_EXPORTER_OTLP_HEADERS with a %20-encoded Bearer and the experiment id, and the agent step unsets VAULT_TOKEN.
  Fails when: the step leaves the token unmasked, hard-codes an experiment id, writes a raw-space header without saying it is decoded, or leaves VAULT_TOKEN in the agent's environment
- r8: A decision record explains the any-ref Vault role for kmctl, partly reversing ADR 0035, with the alternatives rejected (an MLflow access token, an admin-made service account) and the residual that anyone who can push to kmctl gets a one-hour token for its own experiment; the knowledge bundle checks clean.
  Fails when: no new record under .okf/decisions/ names ADR 0035 and the residual, or kmctl check fails
- r9 (judgment): After apply and the kmctl workflow change, an audit run on a pull request branch logs in to Vault, its trace shows under kmctl-audit in MLflow, and the same token gets 403 on another experiment and on the bifrost gateway endpoint.
  Fails when: the run fails to log in, no trace lands in kmctl-audit, or either probe is not refused
