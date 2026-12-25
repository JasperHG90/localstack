---
type: verdict
title: 'Verdict: mlflow-tracing plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-tracing: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T06:45:06+00:00'
slug: mlflow-tracing
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision answers all three round-1 findings. O1 is support only, O2 runs
the job with oidc-auth from its first commit, the plugin store and SECRET_KEY
persist in Postgres and Vault, and spike 5 places the job on orangepi4a. I
found no new risk that could break the approach. One premise mismatch is left
(p4): the facts say P1 is fixed by two support outcomes, and O2 does not say
it fixes P1, though O2 is the outcome that runs the backend and proves it.

## Checked

- Previous verdict plan-reviewer-r1-1 (p1, p2, p3) against the revised plan
  and eval rows r1 to r5.
- Spike 5: README outcome, stdout (node totals, reservations and allocations
  for all five nodes, read with a dash_read token), run.json (exit 0). It
  answers R3. Spike 4 was the run that could not read nodes (403). The
  orangepi4a node page and the ov-dash jobspec say oversubscription is off,
  so `memory` is the enforced cap and Nomad's unreserved figure is what
  counts. 768 MB fits in the 2024 MB free, beside seaweedfs and ov-dash.
- Spikes 1 to 3 again. Spike 3 shows unauthenticated GET / gets 401 (not a
  redirect) under the plugin, so eval r5's "401 from the UI" fits how the
  plugin behaves.
- `deployments/applications/database.tf`: static roles from
  `random_password`, `databases` map with `owner`. One role owning two
  databases (`mlflow`, `mlflow_auth`) fits the map as written, and a static
  role means no ownership churn across migrations.
- Postgres 5432 is open to 192.168.0.0/16 (`deployments/infrastructure/services.tf`),
  so orangepi4a can reach it. The ov-dash firewall entry in
  `deployments/applications/services.tf` and the `ovdash` HAProxy backend
  give the pattern O2 copies.
- Job Vault access: `vault {}` with the shared nomad-workloads role
  (`deployments/infrastructure/machine_roles.tf`), the same pattern
  openviking and ov-dash use for KV under default/<job>/.
- The cross-root client read follows `data.vault_identity_oidc_client_creds.hermes_dashboard`,
  which means the infrastructure root is applied first. O2 holds both roots'
  edits, so the order is inside one outcome.
- Problems, Goals and Outcomes against the prose: they match, except p4.

## Findings

- p1 resolved: O1 is support, and auth and the job ship together in O2.
- p2 resolved: mlflow_auth in Postgres and SECRET_KEY in Vault KV, both
  enforced by eval r1.
- p3 resolved: spike 5 and the operator's choice of orangepi4a.
- p4 open (premise): `fixes`/`goal` misattribute P1 and G1 to support
  outcomes and leave them off O2, the outcome that delivers them.

## Notes

Things the build will settle faster than review: the `vault-workload`
provider needs a client_id/audience even before any workload role exists. If
the plugin will not start without one, eval r1's demand for both issuers needs
a placeholder audience or a change to the row. The OIDC redirect URI must be
the plugin's `/callback` on the https host. The plugin and psycopg2 need to
be in the image or installed at start on arm64, since orangepi4a is arm64.
