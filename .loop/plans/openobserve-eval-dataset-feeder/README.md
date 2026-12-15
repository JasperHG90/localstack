---
type: plan
title: 'Plan: openobserve-eval-dataset-feeder'
description: Copy the spans an OpenObserve eval job judged into its dataset on a schedule, so viking_search_calls fills without a Claude session.
slug: openobserve-eval-dataset-feeder
depends_on:
- openobserve-evals-from-git
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:15:57+00:00'
---

# openobserve-eval-dataset-feeder

## Intent

OpenObserve v1.2.0 has no link from an eval job to a dataset: dataset items
come only from a span reference, an annotation review or manual entry. The
`viking_search_calls` dataset is filled today by a shell script that reads the
eval job's scores from the `_llm_scores` stream, then posts each judged span
as a dataset item with the tool arguments as input, the tool result as
expected output and the judge score in metadata. It runs from a Claude
session's schedule with the root login, so it stops when the session ends.

Run that copy as a Nomad periodic batch job, shaped like
`deployments/applications/services/openobserve-watcher.hcl`, with its own
OpenObserve service account token in Vault instead of the root login. It
works when a new judged `viking_search` span shows up in the dataset within
one period, with no Claude session running.

Known traps from the live trial on 2026-12-14: jq loses precision on the
nanosecond `start_time` (use `_timestamp` as `refTraceStartTime`); the
dataset dedupes by span and counts soft-deleted items, so a deleted item's
span is never re-added; a re-judged span does not update its item.
