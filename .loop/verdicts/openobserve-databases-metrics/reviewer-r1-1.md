---
type: verdict
title: 'Verdict: openobserve-databases-metrics reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-databases-metrics: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T09:29:34+00:00'
slug: openobserve-databases-metrics
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan's intent asks: there is a `pg_monitor` login with its KV copy, an ADR 0044 placeholder and token copy, a single contrib collector job whose config is a native YAML file with no secrets, and the Alloy OpenObserve-leg rename. The knowledge pages and draft ADR 0051 match the code. My own gate_stamp run is green and the eval-row tests assert their `fails_when`. Nothing blocks the commit. r7 can only be judged after the apply.

## Checked

- gate_stamp openobserve-databases-metrics (my run): green, fingerprint 7d7bfb1b…; pre_commit exit 0, cli_tests exit 0, r1 4 passed, r2 6, r3 6, r4 8, r5 3. `kmctl check` printed "all checks passed".
- database.tf: `otel_postgres` joins the shared roles list. That makes it a login role with a `random_password` (special=false, so the env file is safe). It is in no `databases` entry and no reader grant, and `postgresql_grant_role.otel_postgres_monitor` grants only `pg_monitor`.
- secrets.tf: `default/otel-postgres/db` is built from the role and the password. The placeholder has `token = "unset"`, `disable_read = true` and `ignore_changes = [data_json]`. The token copy takes its order from a reference to the placeholder's `.name` and also depends on `openobserve_alloy_token`. Its trigger is `timestamp()` and it puts no secret on the command line. This matches ADR 0044, which has the consumer's root own the KV path, and the consumer is in this root. Vault access works because the shared nomad-workloads policy lets a job read `secret/data/default/otel-postgres/*`, which matches job id `otel-postgres`.
- Jobspec and services.tf: service, count 1, pinned to jetson-orin-nano. The image is the same digest otel-hostmetrics uses. Memory is a hard 128 with no memory_max, and GOMEMLIMIT is 100MiB. The env template writes to `secrets/collector.env`. The config template inlines `config_yaml`, and services.tf escapes `${` to `$${` with replace(). The YAML has no `%{` and no `{{` (the test asserts the second), so neither Nomad's HCL2 parser nor consul-template trips on it. The config lines start at column 0, so `<<-EOF` strips nothing from them.
- config.yaml against r4: the endpoint is 192.168.2.30:5432 and the interval is 60s. The five named metrics are on. I checked the 20 metrics set to off against the receiver's default-on list: together with backends and connection.max they make up all 22. query_sample is on and top_query is off. memory_limiter is first in both pipelines. resource/instance upserts server.address=firebat and service.instance.id=firebat:5432. Logs go to /api/default/v1/logs with `stream-name: _o2_dbm_server`, metrics go to /api/default, and the password and token are `${env:...}`.
- alloy.hcl against r5: the two statements are in `transform "openobserve"` (context span) and match only CLIENT spans with `db.system` and the literal 192.168.2.30. The server.address statement's equality guard means it never adds the key. Tempo still gets spans from the batch processor, not through the transform. The test_alloy change loosens an exact match to a prefix match so the LLM statements must still come first, and the new test pins exactly two database statements.
- Test strength: each row's test reads the real files and asserts the specific values, not constants. In r4, every key in the metrics map is pinned (both the on set and the off set). In r2, the test asserts the placeholder is non-empty and not `o2oi_`-shaped, the alloy name, the depends_on and the timestamp trigger.
- r6 (judgment): openobserve.md describes what fills the Metrics tab, the 60 s interval with spikes /3 and /4 (1444 and 1395 MiB, both over the bar, no OOM), and the firebat rename. postgres.md lists `otel_postgres` and its KV copy. ADR 0051 is a draft, rejects a firebat-only receiver inside otel-hostmetrics, and links ADRs 0044, 0048 and 0049. The nodes pages, placement page, observability pipeline page, C4 text and docs/reference/monitoring.md agree with the code. I found no client data in the diff.

## Findings

None.

## Notes

- A few prose semicolon splices remain, for example in openobserve.md ("…config.yaml`; the password…", "…is off; Top queries…") and ADR 0051 ("…no secret in it; secrets MUST…"). The slop rule says to raise these for a human, not to block on them.
- The plan's R4 text still reads "Waiting on a spike". I accept the builder's reason: the operator's acceptance is bound to that text's hash. Spike /4 is cited in openobserve.md and config.yaml.
- r7 is the live check after the apply: instance firebat, the four panels and the host panels, Top queries, and OpenObserve memory with no OOM restart.
