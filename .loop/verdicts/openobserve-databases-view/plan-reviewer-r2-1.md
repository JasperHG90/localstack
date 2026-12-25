---
type: verdict
title: 'Verdict: openobserve-databases-view plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-databases-view: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T10:16:04+00:00'
slug: openobserve-databases-view
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

p1 is resolved. Spikes 3 and 4 ran the Databases spans, two rollups and 24 h Databases reads together with 24 h log dashboard opens under a hard 1536m limit. Every query returned 200 and nothing hit an OOM. The worst peak was 1361 MiB anon, on a hand-picked two-tab 24 h step, and R3 states that thin margin openly. Spike:openobserve-logs/10 shows the default 1 h dashboard path levels off at 696 MiB. Nothing else I found would break the plan.

## Checked

- Spike 4 (exit 0): README, stdout summary and run.json. Peaks were 967, 968, 1023 and 1299, then 1361 on two tabs after rollup 2. There were 116 reads per endpoint, all 200, no OOM and no restarts. The spike's own outcome calls the headroom against the 1380 bar too thin to call safe for two 24 h tabs, and R3 says the same.
- Spike 3 (exit 1, from a summary bug after the measurements). The memory figures stand: 1261 peak on the same step. Its README and stderr confirm the crash was in summarising the reads, not in the load.
- Spike:openobserve-logs/10 (exit 0): 60 one-hour opens level off, 696 max, 16 MiB between decades. Post-idle opens peak lower. The plan's figure of about 950 MiB for normal use is 696 plus spike 2's roughly 250, which is consistent.
- The span share. Spike 2 says the extra spans are at least 12.8k to 14.7k a day, and at least 36.8k a day (29%) if every `ov_postgres` op runs one statement. R3 still quotes "about 10-11.5%" and "2x that peak" in transactions. But the test rate of 4.1/s held for about 29 minutes is about 354k spans a day, nearly ten times the 36.8k floor. To match it, a real day would need about 28 statements per transaction. A short real burst might pass 4.1/s if a transaction runs about 3 statements, but sustained load is what drives the memtable, and the tests sustained far more than real use would. The evidence covers the floor, so the wording does not change the outcome.
- openobserve-logs still sets 1536 MB (its item 7), and depends_on names it.
- 2.0 facts are unchanged from round 1 and still match the prose.

## Findings

- p1: resolved. Spikes 3 and 4 measured the combined load, and the test span rate is far above the transaction and op floors, so R3 is settled by evidence. Its remaining thin margin applies only to a hand-picked 24 h two-tab case, which R3 names, and O1's after-apply check records a day's memory peak.

## Notes

R3 still states the span share as "about 10-11.5%" instead of "at least 10-11.5%, likely nearer 29%". I did not raise this as a finding because the measured rate is roughly ten times the higher figure. A future reader should treat the percentage as a floor. If the operator often opens two 24 h log tabs at once, a 1536 MiB limit leaves about 175 MiB to the hard limit on the worst run seen. An OOM would restart OpenObserve and would not lose data.
