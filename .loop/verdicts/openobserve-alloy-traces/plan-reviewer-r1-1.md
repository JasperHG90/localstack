---
type: verdict
title: 'Verdict: openobserve-alloy-traces plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-alloy-traces: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-08T21:13:45+00:00'
slug: openobserve-alloy-traces
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spikes 3 and 4 settle R1 and R2: a named org ingestion token can ingest and nothing else, and a second otlphttp exporter on the same batch processor leaves the Tempo leg delivering on 401 and when OpenObserve is down. The cross-root placeholder works as the plan describes. Two things need a revision before building: the Outcomes' touches put the tests in the wrong outcomes (p1), and the mint's trigger runs it while OpenObserve restarts and never reruns it after a data wipe (p2).

## Checked

- Spikes 1, 3 and 4: the README outcomes and the scripts. Spike 1 found only the admin role, so a user login cannot be ingest-only. Spike 3 found that an `o2oi_` token gets 401 on search, users, stream delete and login, that a list returns its full value, that a duplicate name gets 400, that PATCH can disable it and that DELETE gets 405. Spike 4 landed spans with both endpoint shapes and showed the fan-out survives a 401 and a stopped OpenObserve.
- Vault policy: `vault_nomad_workloads.hcl.j2` grants read on `secret/data/<ns>/<job_id>/*`, so job `alloy` in `default` can read `default/alloy/openobserve`. `deployments/infrastructure/identity.tf:479` gives the developer policy `patch` on `secret/data/default/*`, which `vault kv patch` needs. The vault CLI, ssh, jq and curl are all present, and `localstack env` sets up the apply.
- Template re-render: Nomad's consul-template re-reads a KV v2 secret that has no lease on its default lease interval of about 5 minutes. A patched value then re-renders the template, and `change_mode = "restart"` restarts the task inside the same alloc, so the positions in /alloc/data survive. A present placeholder renders as is. Only a missing path blocks. Passing the KV path into `templatefile` orders the write before the job.
- `ignore_changes = [data_json]` on `vault_kv_secret_v2`: refresh sees the patched value and leaves it alone, so infra does not overwrite it unless the resource is replaced.
- Keeping secrets out of state and logs is feasible. The token goes through a pipe into `vault kv patch ... token=-`. The root password can reach the remote curl through `curl -K -` on stdin, which keeps it off argv on orangepi4a. That is a build detail.
- Firewall: `local.firewall_rules.openobserve` admits only .30 today. The Loki and Tempo rules list the same five addresses as `bootstrap/inventory/cluster.ini`. Every Nomad client has a vault block (`nomad_client/templates/nomad.hcl.j2`), and embark already runs `vault {}` on jetson.
- The Tempo leg during the window: otlphttp's sending queue is on by default, so a firewall DROP (connect timeouts, a case spike 4 did not test) fills that exporter's queue and does not block the fanout. The 401 on the placeholder is a permanent error that drops only that leg.
- The sibling plan tempo-to-openobserve agrees with item 6: the Grafana user stays admin through the users API. Its Grafana on .47 gets 5080 from this plan's O3.
- Problems, Goals and Outcomes against the prose: kinds, goals, fixes and needs fit. O4 needs O2 and O3 for its live check, even though its code can apply before them.

## Findings

- p1 (premise): `new:cli/tests/test_alloy.py` sits in O4's touches, but O1, which O4 needs, is checked by it. The tests that O2 and O3 name have no file in any touches. plan.split works from these facts, so the tests would end up in the wrong ticket or nowhere.
- p2 (missing): a `modify_index` trigger fires exactly when OpenObserve is restarting (detach defaults to true), and the plan has no readiness wait, so a later edit to the OpenObserve job can fail the apply. A wipe of the host volume deletes the token without changing `modify_index`, so Alloy 401s quietly and the plan gives no way to recover.

## Notes

- Hardening, not blocking: rendering the token into `local/config.alloy` makes it readable through `nomad alloc fs`. Writing it to a file under `secrets/` and reading that with `local.file` (`is_secret = true`) would keep it out of reach. The token can only ingest, so the exposure is small.
- tempo-to-openobserve's Intent still says `mlflow-to-openobserve` leaves traces going to both stores. This ticket now does that. Fix that sentence in the sibling plan's own review.
- An Alloy jobspec change makes a new alloc on every node, and `/alloc/data` is not sticky, so file positions reset. That already happens on every Alloy change and is not caused by this plan.
