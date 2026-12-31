---
type: verdict
title: 'Verdict: reports-arrive-once plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of reports-arrive-once: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:32:17+00:00'
slug: reports-arrive-once
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Nothing found that breaks the plan. One id for all tries is the right choice with Hermes 1.1.2, and the spike and the source both support it. Two rare cases behave like the one the plan accepts. The pages should not say that only one is left (see Notes).

## Checked

By reading only. I ran none of the code.

- **The listed risk.** The spike's output shows both routes accept the Standard Webhooks signature with the present secrets, and a repeat is sent once. `_validate_signature`, `_SIGNED_DELIVERY_IDS` and the pin `signature: generic` in Hermes's `webhook.py` agree with it.
- **One id for all tries.** The id is claimed only after the signature, rate limit and parsing, so 404, 429 and 400 take no id. A receipt that cannot be written gives 503 and the id is not kept in memory. A failed send, by result or by exception, releases the id in memory and on disk, then answers 502. So Hermes's own refusals can be tried again with the same id.
- **A new id after a refusal, the alternative.** The sender cannot tell Hermes's 502 from one of agentgateway or HAProxy. A new id would send the report again whenever a proxy fails after the delivery, which is the reported problem.
- **Times.** Tries stop starting an hour after the first one, and Hermes remembers for an hour from the accepted try, so a repeat does not outlive the memory. Each try signs a new timestamp, so the 300-second window holds.
- **Going back.** The older `webhook.py` copy on this machine, which I take to be 0.23.4 because it burns ids as Hermes's page describes, also accepts this signature under `generic`. Going back does not turn every report into a 404.
- **Facts against prose.** Problems, outcomes, `needs` and `touches` match the prose. The proposal does still say "not deployed yet".

## Findings

None.

## Notes

For the builder. None of these needs a new plan.

- **A second case loses a report.** If Hermes is stopped or crashes during a send, the receipt is already on disk and nothing releases it: `_handle_deliver_only` catches `Exception`, which a cancelled task does not raise. The repeat is answered `duplicate`, and `Send` counts it as delivered. With 0.23.4 a restart cleared the memory. The window is the length of one send, longer when Telegram is failing. Name it on Hermes's page beside the case where the gateway gives up.
- **A report can still arrive twice.** When Telegram takes the text but its answer is lost, the adapter raises, Hermes answers 502 and releases the id. The next try sends the text again. This is so today too. The correction in ADR 0075 should narrow the accepted risk to this case, not say that it is gone.
- **Tests that hold the old rule.** `TestARefusedDiagnosisReportIsSentAgain` in `alerts_test.go` demands two different ids, and `hermes` in `report_test.go` keeps the id of a failed delivery. Both must change, as `checked by` implies. The comments in `report.go` about ids become wrong as well.
- **Two ways back.** Hermes's page has "Going back to 0.23.4" (on the Mac) and "Going back to radxa". The warning about ids applies to both.
