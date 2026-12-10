---
type: spike
title: Spike openobserve-databases-view/2
description: does a psycopg CLIENT span per OpenViking statement (2x the live peak rate, 4.1/s, on production-peak background spans) plus the db_monitoring rollup and 24 h Databases page reads keep OpenObserve Enterprise v1.2.0 under 1536m without OOM, and how far above idle does anon go?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:02:27+00:00'
slug: openobserve-databases-view
n: 2
outcome_written: true
---

# Spike openobserve-databases-view/2

does a psycopg CLIENT span per OpenViking statement (2x the live peak rate, 4.1/s, on production-peak background spans) plus the db_monitoring rollup and 24 h Databases page reads keep OpenObserve Enterprise v1.2.0 under 1536m without OOM, and how far above idle does anon go?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-dbload/dbload_spike.py
```

## Outcome

**Exit 0: R3 does not hold at 1536m.** Live load, read beforehand (Prometheus, one exporter job; the two jobs scrape the same database, so a bare `sum` doubles it): openviking showed **12,820 transactions on the last day, 14,668/day over 7 days, a peak hour of 1.19/s and a peak 5 min of 2.03/s** (20 rollbacks/day). OpenObserve held **128,071 trace spans/day** (traces go back about 24 h), **36,808 of them `ov_postgres.*`**, with a busiest hour of 8,135 spans. New CLIENT spans add at least 12.8k to 14.7k/day, **10 to 11.5% of today's spans**. If every `ov_postgres` op runs at least one statement, they add at least 36.8k/day (29%). `live_counts.py` holds those queries.
- Local OpenObserve Enterprise v1.2.0 (production digest and env minus S3/OpenFGA, `--memory 1536m`, 4 CPUs), psycopg-shaped CLIENT spans (spike 1's attributes, 40 invented statement shapes plus variable IN-lists) at **4.1/s, 2x the peak 5 min**, on 2.3/s of background spans. Idle anon **187 MiB**, background only 190. After a 4.5 h backfill (103,454 spans) it was 292. Live for 1,387 s, with two tabs reading `/databases` and `/queries` over 24 h every 30 s (94 reads each, all 200, slowest 0.16 s), it peaked at **439 MiB anon** (703 memory.current), about 250 above idle. **No OOM kill, no restart.** Two rollup ticks wrote 39 and 37 `_o2_db_stats` rows, with no db_monitoring warnings.
- The rollup never processed the backfilled windows (0 before live). Once a rollup exists, the pages read only rollups plus the tail after `data_through`.
- Limits: local disk, not S3. x86. No log dashboards open at the same time, so this 250 MiB has to fit beside spike:openobserve-log-dashboards/4's 24 h peaks. The 24 h reads covered only about 30 min of rollups (a day is about 96 windows of about 38 rows). OTLP JSON was sent straight to OpenObserve, not through Alloy.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbload_spike.py`: a copy of `/tmp/claude-1000/spike-dbload/dbload_spike.py`, which the command used
- `files/live_counts.py`: a copy of `/tmp/claude-1000/spike-dbload/live_counts.py`, which the command used
