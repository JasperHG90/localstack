---
type: spike
title: Spike tempo-to-openobserve/4
description: can OpenObserve Enterprise v1.2.0 hold the five OpenViking trace panels as a native dashboard pushed idempotently from a JSON file over its API (stable id or find-by-title, PUT hash), readable by the viewer role and closed to the o2oi_ ingest token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:34:16+00:00'
slug: tempo-to-openobserve
n: 4
outcome_written: true
---

# Spike tempo-to-openobserve/4

can OpenObserve Enterprise v1.2.0 hold the five OpenViking trace panels as a native dashboard pushed idempotently from a JSON file over its API (stable id or find-by-title, PUT hash), readable by the viewer role and closed to the o2oi_ ingest token?

The command exited 0:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-dash/spike_dashboard.py
```

## Outcome

**Yes, with find-by-title: OpenObserve Enterprise v1.2.0 (OpenFGA on) held the five OpenViking panels as a dashboard pushed three times from one JSON file. All 44 checks passed, exit 0.**
- API: `POST /api/default/dashboards?folder=ID` ignores any `dashboardId` in the body and mints its own. Titles need not be unique, so a second POST makes a duplicate. `?title=` on the list is a substring match. `PUT /api/default/dashboards/ID?folder=ID&hash=H` needs the current `hash` from the list or GET: without it you get 500, with a stale one 409. Every PUT changes the hash, even with the same body. `DELETE` returns 200. Folders (`/api/v2/default/folders/dashboards`) also mint their own `folderId`, but a folder name is unique (400 on repeat). So `files/openobserve_push_dashboard.sh` finds the folder by name, finds the dashboard by exact `.title` with jq, then POSTs or PUTs with `hash`, and fails when it finds more than one. Pushes 2 and 3 kept the same id and still left 1 dashboard and 1 folder.
- Shape (`files/openviking.dashboard.json`): `version: 8` (the UI's current one), `tabs[].panels[]` with `queryType: "sql"`, `queries[0].customQuery: true`, `fields.stream: "default"`, `stream_type: "traces"`, and SQL aliases `x_axis_1`/`y_axis_1`/`breakdown_1` that match `fields.x/y/breakdown[].alias`. The filter is a group object, and layout is on a 192-wide grid. GET gave back v8 with all 5 panels, and their SQL and layout were byte-identical. Each panel's SQL returned rows via `_search?type=traces&search_type=dashboards`: 60/60/120/60/60 rows from 240 synthetic spans.
- Roles: the built-in `viewer` can list, GET and run panel queries, but gets 403 on PUT, POST and DELETE. `editor` can create. An `o2oi_` ingestion token got 401 on every dashboard and folder route and could still ingest.
- This settles R1. Limits: one local arm64 run with SQLite metadata. The UI rendering the panels was checked by API only (no browser), and the push went straight to the port, not through an SSH tunnel.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_dashboard.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-dash/spike_dashboard.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-dash/common.py`, which the command used
- `files/openobserve_push_dashboard.sh`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-dash/openobserve_push_dashboard.sh`, which the command used
- `files/openviking.dashboard.json`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-dash/openviking.dashboard.json`, which the command used
