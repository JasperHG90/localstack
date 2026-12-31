---
type: verdict
title: 'Verdict: price-local-and-jev-models reviewer round 1'
description: 'reviewer verdict for round 1 of price-local-and-jev-models: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T13:17:03+00:00'
slug: price-local-and-jev-models
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. The prices, unit and patterns are right, the older entries are unchanged and both docs pages agree with the code. Five small findings remain, none blocking. Two are gaps between the tests and rows r3 and r4. f1 and f2 are test-mismatch, which blocks by default. I set them non-blocking because the shipped data and script are correct and each fix is a line or two.

## Checked

- Gates: not rerun, because the dispatcher asked for that on a busy machine. I read the recorded stamp 124913231ff5: green, with pre_commit, cli_tests, r1, r2, r3, r4 and r6 passing. In a copy outside the worktree, test_openobserve_agent_mapping.py gave 26 passed.
- Existing entries: compared main's model_pricing.json with this one as parsed JSON. Every old entry is equal and only the two Mac models and jev are new.
- Mutations of model_pricing.json, in the copy: 15 run, 13 caught. Caught: Jev at 0.042, 4.2e-7 and 4.3e-8, a paid output, a second tier, four pattern changes, and for the Mac models a price, a wrong pattern, a disabled entry and a missing one. Survived: Jev disabled (f1) and the Jev pattern without its closing $ (f3).
- Mutation of the push script, rounding the price to six decimals: caught by the r4 test.
- r1: the test asserts the row's conditions, bare and with local/.
- r2: the test asserts all the names the row lists.
- r3: the price and output are asserted over a single tier. Enabled is not (f1).
- r4: the test takes a shortcut (f2). I wrote the literal scenario in the copy, an empty store and then a second run on what the first stored, and it passes, so the script is right.
- r5 (judgment): met. I read the spike's script and output, and did not rerun it. The v1.2.0 enterprise image, pinned by digest, gave 1,000,000 input tokens at 4.2e-08 a cost of 0.042, which is per token and agrees with the r3 test. It used the same pattern as the file.
- r6: both pages give 0.042 and neither says Typesafe keeps built-in prices.
- List price: docs.typesafe.ai/models, fetched today, gives a standard price of $0.042 per Mtok for Jev 1.13, 1.14 and 1.16, with free output.
- Docs: read both changed paragraphs against the JSON, the push script and the spike. kmctl check passed.

## Findings

- f1: a disabled definition prices nothing, and the shared enabled check now skips Jev because it runs over _free().
- f2: the second run is checked against a store the test builds, not the one the first run left.
- f3: the row's list of names does not cover a suffix after the version.
- f4: the name says every model the gateway serves; the body covers the free ones.
- f5: lines 255 and 256 are over 80 characters.

## Notes

- The provider's page gives jev-1.16.0 an introductory price of $0.021 through December 31, 2026 (UTC). The standard $0.042 applies from January 1, 2027, so the entry overstates 1.16 calls only until midnight UTC tonight. Nothing to change.
- The same page charges 1.1 times the rate on api.us.typesafe.ai. The entry would be low if the gateway ever used that endpoint.
- The real check, new spans showing free or a cost, comes after the apply.
