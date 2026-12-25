---
type: spike
title: Spike openobserve-log-dashboards/2
description: can OpenObserve Enterprise v1.2.0 SQL on logs streams express the planned panels (case-insensitive word-boundary regex on body, histogram count by task/host, top-20 GROUP BY, newest 100 with LIKE, one query over nomad and journal, a last-5-minutes stat), and does a v8 stream_type logs dashboard save and run?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:50:01+00:00'
slug: openobserve-log-dashboards
n: 2
outcome_written: true
---

# Spike openobserve-log-dashboards/2

can OpenObserve Enterprise v1.2.0 SQL on logs streams express the planned panels (case-insensitive word-boundary regex on body, histogram count by task/host, top-20 GROUP BY, newest 100 with LIKE, one query over nomad and journal, a last-5-minutes stat), and does a v8 stream_type logs dashboard save and run?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/r2_sql.py
```

## Outcome

**R2 does not hold (exit 0): every panel shape works, but two need a different form from the obvious one.** Local docker, invented data. The streams were seeded as in spike 1 (real journal source, 240 nomad and 120 journal rows), and each answer was compared with what was written.
- (a) **`re_match` cannot be used with `\b`.** `re_match(body, '(?i)\b(error|exception|traceback|panic|fatal)\b')` returned 0 of 112 nomad and 0 of 45 journal error lines. A side probe found that any `\b` or `\B` in `re_match` matches nothing, while `(?i)` alone works. The working forms, both exact (112/112, 45/45, words like `errors`, `terror`, `no_error_here` and `IllegalStateException` correctly not matched): **`regexp_like(body, '(?i)\b(error|exception|traceback|panic|fatal)\b')`** and **`body ~* '\b(error|...)\b'`**. Errors per task with `regexp_like` matched exactly too.
- (b) `histogram(_timestamp, '1 minute')` and `histogram(_timestamp)`, each with `count(*)` broken down by `task` or `host`, gave exact sums per series (journal: 20 one-minute buckets).
- (c) `GROUP BY unit, host ORDER BY n DESC LIMIT 20` was exact and ordered. A null `unit` comes back as a missing key, not `null`. `LIMIT 20` capped 240 groups to 20.
- (d) The newest 100 with `task LIKE 'bifrost%' ORDER BY _timestamp DESC LIMIT 100` gave 100 rows, all bifrost, newest first, also with `size=100`.
- (e) `UNION ALL` of `nomad` and `journal` works, plain, in a subquery and with a literal `'nomad' AS src` column: 84/84 rows, sorted across both streams.
- (f) **`_timestamp >= now() - interval '5 minutes'` gives HTTP 400** (Int64 vs Timestamp). `to_timestamp_micros(_timestamp) >= now() - interval '5 minutes'` and `_timestamp >= (CAST(to_unixtime(now()) AS BIGINT) - 300) * 1000000` both gave 26 of 120 rows inside a 3 h range, matching what was written.
- A v8 dashboard with three `stream_type: "logs"` panels (line by task, `regexp_like` metric, bifrost table) saved with POST and came back on GET with identical SQL. Each panel query ran via `_search?type=logs&search_type=dashboards`.
- This settles R2, given the plan writes the regex with `regexp_like` (or `~*`) and the 5-minute stat with `to_timestamp_micros(_timestamp)`. Limits: one run, and the panels were checked through the API only, not rendered in the UI.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_sql.py`: a copy of `/tmp/claude-1000/spike-logviews/r2_sql.py`, which the command used
- `files/seed.py`: a copy of `/tmp/claude-1000/spike-logviews/seed.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
