---
type: verdict
title: 'Verdict: openobserve-tool-calls-sql plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-tool-calls-sql: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:53:56+00:00'
slug: openobserve-tool-calls-sql
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The approach still holds, and both round 1 findings are settled. Spike 5 measures prod arrival lag (max 81 s over every stored chat span with tool calls), and the 10 minute delay covers Bifrost's worst case of about 360 s. The merged O2 keeps the script and Terraform arguments together. One fact mismatch of the same kind as p2 remains: O2 is marked as shippable first, but it depends on the files O1 writes (p3).

## Checked

- Spike 5: README, stdout, run.json. The query covers all 1180 chat spans with tool calls in retention (about 3 days), and none lacks an ingest time. The 360 s bound comes from the Bifrost timeouts and `max_retries` cited in the spike. A 600 s delay settles risk 3.
- Risk 2 now names the gap you get if the POST fails after the deletes. That gap is accepted and documented under O3/r7.
- The draft SQL: it reads only chat spans, so execute_tool rows it writes back are never read again. `row_number() OVER (PARTITION BY span_id)` with no ORDER BY gives each call in a span a distinct id. Each window is read once, so an id that changes between runs does no harm.
- r8 now catches both misses and doubles, keyed by parent span and call id.
- facts.json against the prose, and services.tf lines 391-399. The Terraform today passes tool_call.vrl and tool_calls_pipeline.json to the push.

## Findings

- p1: resolved by spike 5 and the 10 minute delay.
- p2: resolved. O3 was merged into O2, so the script arguments, the Terraform and the VRL deletion change together.
- p3: O2 claims `needs: none`, but its own check (Terraform passes the SQL and pipeline files) needs `tool_calls.sql`, and only O1 creates that file. Its cutover also POSTs `tool_calls_pipeline.json`, which stays the realtime 21-edge graph until O1 rewrites it. If plan.split put O2 first, applying that ticket would either fail on a missing file or delete the functions and then post a pipeline that still uses them. The dependency runs both ways, and lint forbids a cycle. So either move the SQL and pipeline JSON into O2's touches (O1 stays the live behaviour that needs O2), or make O1 and O2 one outcome.

## Notes

- No new risk to the approach found. p3 is a fix to the facts only.
