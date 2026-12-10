---
type: verdict
title: 'Verdict: openobserve-databases-view reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-databases-view: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T14:17:08+00:00'
slug: openobserve-databases-view
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The Dockerfile installs psycopg and dbapi instrumentation 0.61b0 with `--no-deps` through `pip --python /app/.venv/bin/python`, which is the shape spike 1 proved. The tag moves to v0.5.6-3 in services.tf and in both older pin tests. The jobspec sets PYTHONPATH to the auto_instrumentation folder. The knowledge pages and the monitoring reference match the plan and the spikes. My gate stamp is green. One small docs gap is left: the application README's file table does not list the new install.

## Checked

- Read the staged diff (`git diff --cached`) and every changed file in full where it matters: Dockerfile.openviking, openviking.hcl (the one `env` block, the `python -m ov_ext ... --with-bot` command), the services.tf pin, the new test, both edited pin tests, both .okf pages and docs/reference/monitoring.md.
- Install step: it matches the plan's step 1 and the corrected shape in spike 1's outcome. The comment explains why it differs from the `--target` steps above it.
- PYTHONPATH: the path matches the venv layout the other steps use (`/app/.venv/lib/python3.13/site-packages`). No other PYTHONPATH or sitecustomize is set in the image or jobspec that it would override. The jobspec comment is new text in a jobspec this change already edits, so it adds no extra re-register.
- r1: `_instrumentation_step` finds exactly one RUN step with comment lines removed. The test asserts the sorted package list is exactly the two packages at `==0.61b0`, that the step starts with the `pip --python /app/.venv/bin/python install` prefix, that `--no-deps` is present and that `--target` is absent. Each part of fails_when would turn it red.
- r2: the test asserts the services.tf pin equals `v0.5.6-3` exactly and that the PYTHONPATH env value equals the full folder path. The regex reads the only `env` block in openviking.hcl, which is the openviking task's.
- r3: both pages mention psycopg, and both state that the instances view stays empty.
- Docs facts: namespace `openviking` matches the database in the (commented) reflect DSN. The "PostgreSQL" dashboard title matches deployments/applications/openobserve/dashboards/postgres.json. The memory figures in openobserve.md match the plan's R3 (spikes 2 and 4).
- No new .tf file and no client data. Spike names (quornelt, spkdbv-pg) appear only in the spike and are not copied into the change.
- gate_stamp openobserve-databases-view: green, fingerprint 8c811db3. pre_commit exit 0, cli_tests exit 0, r1 2 passed, r2 2 passed, r3 exit 0 (1584 tests).

## Findings

- f1 (docs, non-blocking): applications/openviking/README.md:9 says the derived image is upstream plus ov-postgres, ov-retrieval and psycopg. After this change it also carries the OpenTelemetry psycopg/dbapi instrumentation, so the table is incomplete. Add the instrumentation to that row. A plain fix is enough.

## Notes

- r3's command runs `grep -qi 'psycopg' A B`, which exits 0 when either file matches. It does not enforce "either page omits" as written. Both pages match today, so this is a weakness in the signed row, not in the build.
- The auto_instrumentation `initialize()` strips its own folder from PYTHONPATH, so child Python processes are not instrumented. Spike 1 ran a script, not ov_ext. If ov_ext or `--with-bot` runs Postgres work in a spawned child, those statements send no spans. The after-apply judgment row r4 covers this.
