---
type: verdict
title: 'Verdict: openobserve-tool-call-payloads reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-tool-call-payloads: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T22:40:54+00:00'
slug: openobserve-tool-call-payloads
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The SQL, tests and docs do what the plan asks, and every gate and eval row from r1 to r4 is green on a fresh stamp. The tail cut is correct, pairing works by id and falls back to position, and the row carries both field sets. r5 is a judgment row and it is not met yet. The live evidence proves the pipeline was replaced in place and the write path works end to end, but it comes from one invented single-round session, and memory was measured with no traffic. The signed row names a real Hermes session, and only that tests the parts that matter on prod. Fail on that alone. The other two findings are non-blocking.

## Checked

- Gate stamp, run by me, not cached: green. pre_commit and cli_tests passed. r1 passed 5 tests, r2 passed 23, r3 passed 1 (docker, production image), and r4 (kmctl check) passed. Fingerprint 41ff90a7...
- SQL, read in full. The offset `length(s) - strpos(reverse(s), reverse(pat)) - 17` for the 19-character pattern lands on the `{` of the last `{"role":"assistant"`. All the functions count characters, so it stays consistent. A JSON string value cannot hold that pattern unescaped, so the cut cannot land inside content. The LIKE filter guarantees strpos > 0. `calls` reads only message 1 of the tail, and `results` reads role=tool from message 2 on, so trailing user messages and older history are ignored. The position fallback only runs in spans with no id match. The span id hash (chat span, result id, result position) is unique per span. Arguments fall back from args to arguments to function.arguments. The SQL reads no output_messages of the chat span, and the final SELECT has no usage, cost or model columns.
- r3 test: the (name, args, result) triples prove each pair, including results sent in reverse order and the position fallback (fc_ against call_ ids). Per-trace counts [2,2,0,2] and the unique span id check would catch duplicates. The older answered call, the unanswered call, the trailing user message, the last assistant asking for nothing, the 1 MB history and the call with no name are all covered. The test also checks the stored pipeline against what the push sends. It meets r3's fails_when.
- r1 test: catches reading output messages, missing columns and usage or model columns. Its check that the whole history is not parsed is narrow (f3).
- r4: ADR 0061 is still `status: draft`. The component page, monitoring reference and ADR all describe request-based rows, the id or position pairing, and answered calls only. One stale line remains in the ADR (f2).
- Spikes 1 to 6 match the claims the docs cite (spike 3 is the OOM, spike 4 the fc_/call_ mismatch, spike 5 the 130 ms and 706 MB figures, spike 6 the 5 in 1541).
- r5 judged against the coordinator's evidence (I did not query prod): the same pipeline id, one pipeline of that name and no tool_call_* functions means met. 22 runs with 0 errors is fine. The invented session gave exactly 2 rows with correct payloads and parent and no duplicates, which shows the prod write path keeps the fields. Memory of 914 to 1003 MiB of 1536 with no new restart was measured with no chat traffic, so it shows the idle cost, not the cost under load. No real Hermes session yet, so not met (f1).

## Findings

- f1 (missing, blocking): r5 needs the real Hermes session the row names. The invented session had one tool round, so it cannot show that a multi-turn session never repeats a call id, which is the main risk of reading the history. It also did not test real result sizes on the prod write path, or memory while the pipeline parses real histories. Once the poller sees a Hermes session with several tool rounds, past the 10 minute delay, a narrow round needs only counts: rows equal to pairs, 0 duplicate call ids in the session, 0 empty payload fields across all four fields, and memory and restart count over the windows that held that traffic. Spike 5 makes me expect a pass. If the operator accepts the invented session in place of a Hermes one, that is their call to make, not mine.
- f2 (docs): ADR 0061's 'Every call in a reply counts' is now false, and should say every answered call counts. Also remove the stray blank line in Risks we accept and rewrap the long line in the component page's tests paragraph.
- f3 (test-strength, r1): the whole-history check matches only one spelling of the regression. Tighten it as the claim says.

## Notes

The 63 older rows without payload come from before the switch, as expected. Docs do not mention the one-time double row at the switch, which the plan's Intent names. It has already happened and will not recur, so I raise no finding.
