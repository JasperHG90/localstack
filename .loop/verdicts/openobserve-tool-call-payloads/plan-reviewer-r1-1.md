---
type: verdict
title: 'Verdict: openobserve-tool-call-payloads plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-tool-call-payloads: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T21:49:14+00:00'
slug: openobserve-tool-call-payloads
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 1 shows the pipeline write path keeps both field sets and the v1.2.0 card reads `gen_ai_input/output_messages`. Spike 2 shows a single Bifrost message shape. Spike 5 shows the tail-only SQL at 130 ms per window and a 706 MB peak of 1536 on the production image over the busiest real hour, with position fallback pairing all 276 real Claude Code results. One gap is open: the contract cannot detect the same call written twice under two parents, and nothing has measured how often callers resend an identical tail. The fix is cheap (a spike count and a stronger r5), but it changes what "exactly one row per paired call" is checked against, so it needs a second look.

## Checked

- Spikes 1 to 5: README outcomes, stdout, stderr and run.json. Spike 3's OOM came from the whole-history numbering. Spike 4's 0 rows came from the `fc_`/`call_` id mismatch. Spike 5's SQL is the candidate at the scratchpad draft2 path, and it cuts the history with `strpos(reverse(...))` before `cast_to_arr`.
- Candidate SQL against the current `tool_calls.sql`, the pipeline JSON, `scripts/openobserve_push_genai_settings.sh` and `cli/tests/test_openobserve_tool_calls.py`. The push already PUTs in place with the stored `pipeline_id` and version, which keeps the cursor, as the plan says. The existing docker test runs the SQL through `_search` and checks the pipeline is stored as sent. That matches r3.
- Locally, on the exported busy-hour file in the scratchpad (counts only, no prod query): all 550 spans are Claude Code (`jasper-laptop-cc`). There are 276 distinct last-assistant tails in 276 spans, so no repeated tail in that hour. Hermes is absent from the performance and pairing data. Spike 2's 12/12 id-match check for Hermes covers its pairing.
- Outcomes against the prose: O2 (SQL, pipeline, tests), O1 (live, needs O2) and O3 (docs and ADR) match the intent and the eval rows.

## Findings

- p1: the plan reads rows per chat span, so a caller that sends the same tool_calls/results tail twice (a retry, a fallback, a side request with the same history) gets two rows for one call under two parents. r5's checks ("no two rows share parent span and call id", "rows equal the pairs the SQL finds") both pass in that case, so the live check cannot catch the double counting the intent rules out. Spike question, run with a light read query of the kind spike 2 used, or on an export checked locally: over the last 7 days, per agent (Hermes, Claude Code, unnamed), how many (session, last-assistant tool_call ids) tails appear in more than one chat span? If the count is zero or near it, state it as a known limit. Either way, r5 should check that no call id appears twice in the session, not only under one parent. If the count is material, the SQL needs a dedup rule before the plan goes ahead.

## Notes

- The candidate SQL, with CTEs, `row_number`, the anti-join and `UNION ALL`, has run only through `_search`, never as the scheduled pipeline. Spike 1 ran a different SQL through the pipeline. The SQL on main already uses CTEs and `row_number` in the pipeline, so this is unlikely to fail, and r5 would catch it. This is not a finding.
- Prod's baseline memory may sit above the local 593 MB. The query added about 113 MB locally. r5's 30-minute memory watch covers this.
