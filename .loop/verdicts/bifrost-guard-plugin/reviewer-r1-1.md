---
type: verdict
title: 'Verdict: bifrost-guard-plugin reviewer round 1'
description: 'reviewer verdict for round 1 of bifrost-guard-plugin: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-17T19:32:21+00:00'
slug: bifrost-guard-plugin
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The guard works. On the real v1.8.1 image the config rendered from `gateway.yaml` masks an invented Vault token everywhere the plan promises, leaves clean calls alone and marks the right spans. Both points the builder had not verified hold as far as they can be tested without a deploy. Two small things are left: a few gaps missing from the docs, and one check the plan asked for that nobody reports having done. Neither needs another review round, unless the check in f2 leads to a changed pattern.

## Checked

- **Gates.** `gate_stamp` is green on tree 3409e754: `pre_commit`, `cli_tests` and rows r1 to r5, none cached.
- **r1 to r5.** I read each test. They run the patterns taken from the rendered config. r1 covers every pattern, and its JSON half would fail on a pattern that starts with `\b`. r2 parses the masked arguments and compares the other fields. r3 holds the near misses the row names. r4 and r5 pin the action, scopes, single guard, template markers and attribute. The twelve patterns equal `patterns.json` of spike 7.
- **r6, pass.** The builder's script passed on all three APIs: four places masked, the clean call the same as without the guard, the span `true` or `false`. It uses the test helper's rendering and drops the keys and rules, so I also wrote my own. Mine took the config out of the rendered jobspec, ran it through `model_sync.py`'s `build`, and kept the virtual key and the authorization rules. Sign-in by token, the UI, the A2A route and the database were left out. The token was masked in streamed calls, on both attempts of a retry over two keys, in the system, developer and assistant roles, in text parts, in tool results made of blocks, in nested tool input, in Gemini called through chat, and in the responses item types I tried.
- **Nomad template.** I rendered the whole jobspec with Terraform and parsed it with the Nomad client, offline. The `gateway.json` template came out equal to Terraform's value, for both tasks. It holds no `{{`, so the template pass has nothing to fill in. A deploy was not tested.
- **The `gateway_masked = 'true'` filter, confirmed.** The gateway sends the value as a string, not a boolean. I sent the captured spans to the pinned OpenObserve image on a closed network. The column is `Utf8`, and the filter returned the masked call only. The path through Alloy was not tested.
- **r7.** Every known gap of the plan and the build notes of the round 3 plan verdict is on the reference page, and the component page says why the guard masks. f1 lists what my runs added.
- No live system was contacted. The containers and networks were removed.

## Findings

**f1 (docs, not blocking).** These passed unmasked on the real image and the list does not name them:

- `/v1/completions`, and Gemini's `/v1beta/models/gemini/NAME:generateContent`. They may be what "passthrough routes" means, but a reader cannot tell. Name them.
- `aws_secret_access_key     = KEY`. The pattern allows four characters between label and key, so aligned config files pass. The table row says the label and then `=`, `:` or a space, which claims more. `Aws Secret Access Key: KEY` passes too.
- `bsn 123 456 782` and an IBAN grouped with dashes. The list names only dots for the BSN and lower case for the IBAN.

Adding these to the list is enough. The patterns need no change.

**f2 (missing, not blocking).** The plan says to check the `AQ.` prefix against the shape of the cluster's own key while building. Reading Vault was outside this review, so I could not do it. Have someone allowed to read the key compare only its prefix and length with the pattern, and say the result on the component page without the key. If the shape differs, the pattern changes, and spike 7's script and a review must follow.

## Notes

- Chat `metadata` also passes unmasked. The page says which parts it reads, so this is not a wrong claim.
- O2's lookup of one masked and one clean call in the live OpenObserve is still to do after the deploy.
