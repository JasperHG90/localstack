---
type: spike
title: Spike openobserve-databases-view/1
description: in the OpenViking v0.5.6-2 image, does env-only psycopg auto-instrumentation (instrumentation-psycopg/-dbapi at the venv's 0.61b0, PYTHONPATH=auto_instrumentation) give one CLIENT span per psycopg_pool statement under OpenViking's own TracerProvider, and do OpenObserve Enterprise v1.2.0's /db_monitoring/databases and /queries show them in the live tail and after the 900 s rollup?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T08:27:13+00:00'
slug: openobserve-databases-view
n: 1
outcome_written: true
---

# Spike openobserve-databases-view/1

in the OpenViking v0.5.6-2 image, does env-only psycopg auto-instrumentation (instrumentation-psycopg/-dbapi at the venv's 0.61b0, PYTHONPATH=auto_instrumentation) give one CLIENT span per psycopg_pool statement under OpenViking's own TracerProvider, and do OpenObserve Enterprise v1.2.0's /db_monitoring/databases and /queries show them in the live tail and after the 900 s rollup?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-dbview/dbview_spike.py
```

## Outcome

Exit 0: R1 and R2 both do not hold, with one change to the plan's install step.
- **R1.** The v0.5.6-2 venv has opentelemetry-instrumentation 0.61b0 (API/SDK 1.40.0), and instrumentation-psycopg/-dbapi 0.61b0 exist and load. **The plan's `pip install --no-deps --target site-packages` shape breaks:** `opentelemetry/` is a namespace package that already exists, so without `--upgrade` pip skips it ("Target directory ... already exists") and nothing is importable, and with `--upgrade` it replaces the whole `opentelemetry/` folder, so `opentelemetry.sdk` is gone. `/usr/local/bin/python3.13 -m pip --python /app/.venv/bin/python install --no-deps ...==0.61b0` works. With that install and PYTHONPATH set to the auto_instrumentation folder, sitecustomize ran with no distro, psycopg was wrapped at start, and after OpenViking's own `init_tracer` (gRPC) it gave 12 CLIENT spans for 12 statements. Those ran through a ConnectionPool opened before init_tracer, a pool opened after it, and a bare `psycopg.connect`. Every span had `db.system=postgresql`, `db.name`, `db.statement` with `%s` placeholders (no parameter values) and `net.peer.name`. The only startup output was one "Attempting to instrument while already instrumented" line, because OpenViking calls AsyncioInstrumentor a second time. Nothing broke.
- **R2.** On OpenObserve Enterprise v1.2.0 (production digest and env minus S3 and OpenFGA, ZO_DB_MONITORING_* unset, so the default), the spans were stamped `o2_db_*`. Live tail: `/api/default/db_monitoring/databases` returned one row (postgresql, instance spkdbv-pg, namespace quornelt, 12 calls, service openviking), and `/queries?system=postgresql` returned normalized query rows. The rollup wrote 7 `_o2_db_stats` (logs stream) records at the first 900 s tick. Afterwards both endpoints returned the same rows with `data_through` set. `/instances` stayed empty: it needs metrics.
- Limits: a script, not the real ov_ext server (no `--with-bot`, workers=1 assumed). Spans went straight to OpenObserve over gRPC, not through Alloy. One run with 12 statements, so it says nothing about R3's load.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbview_spike.py`: a copy of `/tmp/claude-1000/spike-dbview/dbview_spike.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/spike-dbview/probe.py`, which the command used
