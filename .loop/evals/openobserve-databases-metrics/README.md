---
type: eval
title: 'Eval: openobserve-databases-metrics'
description: 'Definition of done for openobserve-databases-metrics: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:09:52+00:00'
slug: openobserve-databases-metrics
signoff:
  signer: delegated:jasperginn@gmail.com/databases-metrics-driver
  hash: 7f0db83c683e697ad0d6f32cecdc005220f61eaf11cbd9f25a8b005ce3aa63d3
  at: '2026-12-11T09:09:52+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The applications root creates a login role otel_postgres granted pg_monitor, with its password from the shared random_password set, and writes username and password to KV default/otel-postgres/db.
  Fails when: otel_postgres is not a login role, is not granted pg_monitor, owns a database, or its credential is not written to default/otel-postgres/db from postgresql_role and random_password
- r2: The collector's ingest token path default/otel-postgres/openobserve is written once as a non-empty placeholder that ignores changes and is never read back, and a terraform_data runs the mint script on every apply with token name alloy after Alloy's own token, passing no secret on its command line.
  Fails when: the placeholder is missing, empty, looks like a real token, lacks ignore_changes = [data_json] or disable_read = true; or the copy does not run the mint script with that path and the alloy name, does not run on every apply, does not run after terraform_data.openobserve_alloy_token, or puts a secret on its command line
- r3: A single service job otel-postgres runs the pinned contrib 0.166.0 image with a hard 128 MiB memory, GOMEMLIMIT=100MiB, its collector config loaded with file() from services/otel-postgres/config.yaml, and the Postgres password and ingest token rendered from Vault into an env file under secrets/.
  Fails when: the job is not a service job of count 1, the image is not the contrib digest, memory is not 128 or memory_max is set, GOMEMLIMIT is not 100MiB, the config is not loaded from that file, or the secrets are not rendered into secrets/ as env
- r4: The collector config scrapes 192.168.2.30:5432 every 60s with exactly the metric set spike R1 names (postgresql.backends, postgresql.connection.max, postgresql.blks_hit, postgresql.blks_read, postgresql.deadlocks), query samples on with the db.server.query_sample event, db.server.top_query off, memory_limiter first, a resource processor setting server.address=firebat and service.instance.id=firebat:5432, logs sent to /api/default/v1/logs with header stream-name: _o2_dbm_server, metrics to the OTLP metrics path, and no secret in the file.
  Fails when: the endpoint or interval differs, an extra metric is on or a named one is off, top_query is on or query samples off, memory_limiter is not first, the resource attributes differ, the logs exporter path or stream-name header differs, or the file holds a literal password or token
- r5: Alloy's OpenObserve-leg transform rewrites net.peer.name from 192.168.2.30 to firebat, and server.address the same way only where it is present, on CLIENT spans with db.system; the Tempo leg is untouched.
  Fails when: the statement is missing, matches spans that are not CLIENT spans with db.system, sets server.address where it is absent, or the Tempo exporter receives spans through the transform
- r6 (judgment): The knowledge says what changed: .okf/components/openobserve.md describes what fills the Databases Metrics tab and the firebat rename, .okf/components/postgres.md lists otel_postgres, and a draft decision record says database metrics come from one single-instance contrib collector job, rejecting a firebat-only receiver inside otel-hostmetrics.
  Fails when: any of the three is missing or contradicts the code, or kmctl check fails
- r7 (judgment): After both applies, Infra > Databases lists instance firebat, the Database load, Connections, Cache hit ratio and Deadlocks panels have data, firebat's CPU, memory and network panels show data, Top queries still lists statements, and OpenObserve's memory is recorded with no OOM restart.
  Fails when: the instance is missing, any of those panels is empty, or OpenObserve was OOM-killed
