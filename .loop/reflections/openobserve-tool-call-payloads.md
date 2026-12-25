---
type: reflection
title: 'Reflection: openobserve-tool-call-payloads'
description: The reflection written for ticket openobserve-tool-call-payloads.
tags:
- reflection
generated:
  by: agent:claude-code
  at: '2026-12-12T22:04:58+00:00'
slug: openobserve-tool-call-payloads
---

## What worked

- Moving the performance work onto the local production image, capped at
  prod's 1536 MB, with a plain paged export of the busiest real hour. It
  measured the real thing (130 ms per window, 706 MB peak) with no risk to
  prod, and the same export showed the `fc_`/`call_` id mismatch that sank
  id-only pairing (spike 4).
- Cutting the history string to its last assistant message before any parse
  bounds the work per span: a 1 MB history took 46 ms.
- The plan reviewer's repeated-tail question was cheap to answer from a 7-day
  export counted locally (spike 6), and it made the live check stronger.

## What got in the way

- Incident (spike 3): a spike query that numbered every message of every
  history, carrying the whole array on each numbered row, ran per minute over
  the busiest hour on prod and OOM-killed OpenObserve at 21:37Z. It restarted
  in about 30 s. About 5 embark spans in the 21:37:00 bucket were lost;
  OpenViking spans stayed steady. Lesson: never run an exploratory query on
  prod. Export plain rows, paged, with no parsing on the server, and run the
  heavy SQL on the local production image with prod's memory limit.
- Near-miss: the same quadratic shape would have shipped as the scheduled
  pipeline, running every minute, if the gate had been measured on a quiet
  hour. The gate now uses the busiest real hour plus a synthetic 1 MB history,
  and requires the history be sliced before any unnest, so no row carries the
  whole array.
- Spike 4 first paired results by id only, which looked right on Hermes
  fixtures and gave 0 rows for Claude Code. Check pairing on every caller's
  real shape, not one.
