---
type: eval
title: 'Eval: reports-arrive-once'
description: 'Definition of done for reports-arrive-once: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:33:58+00:00'
slug: reports-arrive-once
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 85b9daa243e9beb0246247f2778132d2766a2e72ff15058bc2ce2d63d644f6b9
  at: '2026-12-31T10:33:58+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: every try of a report is signed in the Standard Webhooks form, over its id, its timestamp and its body
  Fails when: a request that Send posts lacks webhook-id or webhook-timestamp in Unix seconds, or its webhook-signature is not 'v1,' plus the standard base64 of the HMAC-SHA256 of 'ID.TIMESTAMP.BODY' under the secret file's trimmed bytes, or a second try a minute later does not carry the same webhook-id with a newer timestamp and a signature that matches it; the builder writes this test in internal/report/report_test.go and computes the signature in the test, without report.go's own code
- r2: a report whose answer is lost after Hermes delivered it reaches the operator once, from the orchestrator and from the diagnostician
  Fails when: in either test, the first try is delivered and then ends in a connection error, and the operator has not exactly one message, or Hermes was not asked exactly twice; the made-up Hermes in both tests must take the id only from a valid Standard Webhooks signature, answer 404 to any other request, and answer 200 duplicate to an id it delivered; the builder writes or renames these tests in report_test.go and alerts_test.go
- r3: a report that Hermes refused is sent again with the same id and arrives, from the orchestrator and from the diagnostician
  Fails when: in either test, Hermes answers the first try with 502 without delivering and forgets its id, and the operator has not exactly one message after the next try, or the two tries carry different webhook-ids; the builder writes these tests, and they replace TestARefusedDiagnosisReportIsSentAgain, which demands two different ids
- r4: a report that Hermes delivered, but that the gateway answered with an error, reaches the operator once, from the orchestrator and from the diagnostician
  Fails when: in either test, Hermes delivers the first try and keeps its id while the sender gets a 502 or 504, and the operator has not exactly one message, or the sender does not try again and stop at the 200 duplicate; the builder writes these tests
- r5: in the built images, one alert gives one diagnosis at a Hermes that checks the Standard Webhooks signature
  Fails when: local_test.py does not sign its own request with a webhook-signature header, the made-up Hermes refuses the diagnostician's report or that request on cluster-diagnostician, it takes the same secret on cluster-maintainer instead of answering 404, or the alert gives more or fewer than one report; the builder changes signed in cmd/fakes/world.go and post in local_test.py
- r6: the stale statements are gone from the pages, ADR 0075 has a dated correction, and the knowledge bundle is valid
  Fails when: the proposal on alerts still says 'not deployed yet', Hermes's page still says 'A failed delivery burns its id', ADR 0075 has no '## Corrections' heading or no 2026-12-31 or later date below it, or kmctl check at the pinned release fails
- r7 (judgment): the pages say truthfully how repeats work now and which cases remain
  Fails when: Hermes's page does not say that one signed id serves all tries and is forgotten after a refusal, omits either case that can lose a report (the gateway gives up while Hermes still tries, or Hermes stops during a send), or does not warn that both ways back to 0.23.4 bring back an id that stays taken after a refusal; or ADR 0075's correction says that no report can arrive twice, instead of narrowing the risk to a Telegram that took the text but whose answer was lost, or changes the accepted text above it; or the proposal does not say the diagnosis was deployed on 2026-12-31
