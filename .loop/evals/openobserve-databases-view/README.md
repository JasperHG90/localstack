---
type: eval
title: 'Eval: openobserve-databases-view'
description: 'Definition of done for openobserve-databases-view: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:16:59+00:00'
slug: openobserve-databases-view
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 8d999cec60b31796a5bb56d32d4f8700df6106b6e9499bd40cdeaa548b06d735
  at: '2026-12-10T10:16:59+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: applications/openviking/Dockerfile.openviking installs opentelemetry-instrumentation-psycopg and opentelemetry-instrumentation-dbapi at 0.61b0 with --no-deps through pip --python /app/.venv/bin/python, with no --target
  Fails when: either package is missing or at another version, --no-deps or --python /app/.venv/bin/python is missing, or the install uses --target
- r2: O1: openviking_image in deployments/applications/services.tf names tag v0.5.6-3, and the openviking task in deployments/applications/services/openviking.hcl sets PYTHONPATH to the opentelemetry auto_instrumentation folder inside the venv
  Fails when: the tag differs, or PYTHONPATH is missing or points elsewhere
- r3: O1: gates pass and the OpenViking and OpenObserve component pages say OpenViking sends database client spans and that the instances view stays empty
  Fails when: just pre_commit, the cli tests or kmctl check fails, or either page omits the database spans
- r4 (judgment): after the operator pushes v0.5.6-3 and the apply, OpenObserve's default traces stream holds CLIENT spans from service openviking with o2_db_system postgresql, and after one 900 s rollup Infra > Databases lists the Postgres instance with namespace openviking and a non-empty query list; no query row shows parameter values
  Fails when: no such spans arrive, the Databases page stays empty after a rollup, or a query row shows a literal value instead of a placeholder
- r5 (judgment): OpenObserve's peak memory over the first day after the apply is recorded, with no OOM kill or restart
  Fails when: the peak is not recorded, or OpenObserve was OOM-killed or restarted
