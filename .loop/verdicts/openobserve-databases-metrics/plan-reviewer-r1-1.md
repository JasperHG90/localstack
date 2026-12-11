---
type: verdict
title: 'Verdict: openobserve-databases-metrics plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-databases-metrics: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:08:12+00:00'
slug: openobserve-databases-metrics
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spikes /2 and /1 settle R1, R2 and R3, and the operator accepted R4 on the condition, now in the Intent, that the interval is 60 s and memory is recorded after the apply. The code the plan names exists and works the way the plan says. Two of the 2.0 facts say something other than the prose: a draft decision record that no outcome touches, and an openobserve.hcl touch the prose never describes. Both are small, but plan.split reads the facts, so they need fixing and a second look.

## Checked

- R1 and R3 against spike /2. With no OpenObserve setting, query samples sent as logs to stream `_o2_dbm_server` filled Database load (21 points) and activity. The postgresql_* panels match `service_instance_id=~"<instance>(:port)?"`, which the plan's `service.instance.id=firebat:5432` satisfies. The load chart filled with no pg_stat_statements, so there is no Postgres change. The spike's `/db_monitoring/instances` also listed instances fed only by the receiver, so O2 can ship before O3.
- R2 against spike /1. Host panels use `host_name=~"<db_instance>(\..*)?"`, and db_instance comes from `net.peer.name`. With the rename, Top queries and Slowest calls stayed whole. The plan rewrites `net.peer.name` and touches `server.address` only where it is present, which matches.
- R4: the acceptance is in the ticket's accepted_risks. Spike /3 polled every 10 s and the plan polls every 60 s, so the accepted measurement is the heavier case.
- Code: `otelcol.processor.transform "openobserve"` exists in alloy.hcl, only on the OpenObserve leg; Tempo gets the batch output directly. `postgres_host` is the Consul node address in applications/services.tf. `terraform_data.openobserve_otel_hostmetrics_token` and `scripts/openobserve_mint_ingest_token.sh` exist as the plan describes. Roles in database.tf are a `for_each` over `local.roles` with `random_password.password`. `default/bifrost/db` is in applications/secrets.tf.
- Outcome facts: O1 is support and fixes P3. O2 needs O1 and nothing else. O3 needs nothing and can ship alone, because spike /1 filled the host panels from spans alone. Each problem is one cause.

## Findings

- p1: the draft decision record in the Knowledge step is in no outcome's touches. It belongs in O2's.
- p2: O2 touches `deployments/applications/services/openobserve.hcl`, but the prose changes nothing there and says OpenObserve needs no setting.

## Notes

These are not findings because building will show them quickly. The mint script runs `vault kv patch`, which fails when the secret does not exist yet. The hostmetrics token path has a placeholder `vault_kv_secret_v2` in the infrastructure root, so `default/otel-postgres/openobserve` needs one too, either in the applications root's secrets.tf or in the infrastructure root. Spike /1 posted spans straight to OpenObserve, so the OTTL rename through Alloy has not been run yet. At 60 s polls the Database load values may come out lower than at 10 s, but the chart is still non-empty, which is all the outcome asks.
