---
type: verdict
title: 'Verdict: bifrost-local-provider reviewer round 1'
description: 'reviewer verdict for round 1 of bifrost-local-provider: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:35:02+00:00'
slug: bifrost-local-provider
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change adds the `local` custom provider to config.json as the plan asks, fills `LOCAL_API_KEY` from the hand-seeded `default/bifrost/olmx-local` and adds `local` with "*" to the hermes and openviking keys in byte order. The tests pin all of this. Gates and all three command rows are green on my own stamp, and the docs match the code. Nothing blocks.

## Checked

- Ran gate_stamp on the worktree: green, fingerprint 8d4780833236385418a2037e7db6cc001599f179c2ba185bd266ab60d9679975. pre_commit and cli_tests passed, and r1, r2 and r3 each passed one test.
- config.json: base_url, the 60 s timeout and 2 retries (same as embark), allow_private_network and base_provider_type openai are all correct. The 13 ON keys and 13 OFF keys match the plan exactly. Every key name exists in the v2.7.0 AllowedRequests struct (core/schemas/provider.go 411-469, including model_retrieve, decisions and live).
- r1: the test compares the exact network_config dict to embark's values, checks the base type and compares the set of true keys and the set of non-true keys for exact equality. It fails when any value is wrong, an ON key is missing or any extra key is true.
- r2: the test asserts env.LOCAL_API_KEY, the exact template fill from `.Data.data.API_KEY` of `${local_secret}`, the services.tf path and that no applications .tf names the path. It fails on each case in fails_when.
- r3: the test walks every bifrost_virtual_key, takes those with embark "*", requires local with "*" and key_ids "*" and byte order, and requires at least 2 matches. It fails on each case in fails_when.
- r4 (judgment): .okf/components/bifrost.md names the provider, its address and secret path (`secret/default/bifrost/olmx-local`, API_KEY, also in the hand-seeded row), says why it is lowercase (config.json names are lowercased and prefixes are case-sensitive, spike 1) and lists hermes and openviking as the keys that allow it. Pass.
- The rewritten merge comment in bifrost.hcl and bifrost.md: checked against v2.7.0 transports/bifrost-http/lib/config.go mergeProviderWithHash. A provider hash match calls reconcileProviderKeys, which keeps keys that exist only in the DB. A mismatch calls mergeProviderKeys, which drops them. The comment is accurate.
- bifrost_ready re-polls whenever the jobspec hash changes, so the VKs naming `local` apply only after the job that declares `local` is up.
- Grepped docs and .okf for stale provider lists and the removed "every other provider is public" claim. Nothing stale is left. docs/reference/openviking.md and the C4 label are updated.

## Findings

None.

## Notes

A few prose lines the change touched in .okf/components/bifrost.md (lines 41, 90, 147) go past 80 characters. pre_commit does not enforce this, and the file already had long lines. Rewrapping them is optional.
