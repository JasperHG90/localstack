---
type: verdict
title: 'Verdict: reports-arrive-once reviewer round 1'
description: 'reviewer verdict for round 1 of reports-arrive-once: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T11:13:54+00:00'
slug: reports-arrive-once
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Every try of a report carries one id under a signature that covers it, and Hermes 1.1.2 accepts that signature. The tests fail when the behavior breaks, and the pages are true. Nothing to fix.

## Checked

- **Gates.** I ran `gate_stamp reports-arrive-once` myself: green, fingerprint 988cd42f, with `pre_commit`, `cli_tests` and r1 to r6 all passing and none cached.
- **Against Hermes's own code.** I captured a request that `Send` made and gave it to `_validate_svix_signature` from the 1.1.2 source, with a stand-in for its clock check. It accepts the request, and refuses it with another id. `signature: "generic"` allows the `standard` family, and `_SIGNED_DELIVERY_IDS` then uses `webhook-id`. `_handle_deliver_only` releases the id before each 502.
- **r1 to r4, by breaking a copy of report.go.** A new id after a refusal fails r1's test, the refused-report test and the gateway-error test. A new id after a connection error fails the lost-answer and refused-report tests. A wrong order in the signed text, or no `v1,`, fails r1 and tests in both programs. I read these failures by name for the orchestrator only, because my output was cut before the diagnostician's end. The diagnostician's three tests I read: they use the same fake and assert one report, two requests or two equal ids. The unbroken copy passes with `-race`.
- **The one fake Hermes.** It checks the signature over id, timestamp and body, answers 404 otherwise, answers `duplicate` to a delivered id, and forgets a refused one, as 1.1.2 does.
- **Coverage after the move.** The diagnostician's fake no longer calls `t.Error` on a wrong signature. It answers 404, so the report never arrives and the test fails on the missing report. Breaking the signature did fail the diagnostician's tests.
- **r5.** `signed` in `world.go` and `post` in `local_test.py` use the new form. The test asserts one report, 200 on its own route and 404 on the other.
- **r7, by reading the pages against the source.** Hermes's page says that one signed id serves all tries and is forgotten after a failure, names both cases that lose a report, and warns under both ways back to 0.23.4. ADR 0075's correction narrows the risk to a Telegram whose answer got lost, and the text above it is unchanged. The proposal gives the deploy date. The row holds. I took the outage on 2026-12-31 from the plan.
- **Other pages.** A search for the old headers and the old rule found no other stale statement.

## Findings

None.

## Notes

- The fake does not refuse an old timestamp. r1's test checks that each try has the current time, so this hides nothing.
- `Send` itself gives up on an answer after 280 seconds. That has the same effect as the case on Hermes's page where agentgateway gives up.
- Not tested: the real agentgateway and Telegram with the new signature. The first report after the deploy shows it.
