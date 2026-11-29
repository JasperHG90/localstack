---
type: verdict
title: 'Verdict: memex-removal reviewer round 2'
description: 'reviewer verdict for round 2 of memex-removal: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-29T19:17:43+00:00'
slug: memex-removal
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Narrow round 2. The one finding sent back, f1, is fixed. The intro to
docs/explanation/vault-oidc-tokens.md now cites hermes-dashboard only for
rules 1 and 2, says why rules 3 and 4 do not apply to it, and says the rules
came from the laptop CLI client that ADR 0036 removed. Every claim in the new
text matches oidc.tf. The fix introduces nothing new.

## Checked

- Read the new intro (lines 9 to 17) and the four rules below it.
- Checked each claim against `vault_identity_oidc_client.hermes_dashboard` in
  deployments/infrastructure/oidc.tf. Rule 1: the comment there says the ID
  token is the dashboard credential, sent as a bearer. Rule 2: the client uses
  its own `vault_identity_oidc_key.hermes_dashboard` (1d rotation, 7d
  verification), and the page's numbers match. Rule 3: `access_token_ttl = 600`,
  and the comment says it is short because the plugin discards the access
  token, which is what the page now says. Rule 4: the only redirect URI is
  `https://hermes-gateway.lab.orangecluster.nl/auth/callback`, which is not
  loopback.
- Guard test: `uv run --directory cli pytest tests/test_no_memex.py -q` gave
  3 passed.
- `loopctl gate stamp` from the worktree: gates pre_commit and cli_tests pass,
  eval rows r1 to r4 pass, stamp green
  6ea6479a286fd2037276125e151a63fad439b3c6d79da98de2cc98dce3a81137. That
  matches the fingerprint this round is bound to.

## Findings

- f1: resolved. The intro at docs/explanation/vault-oidc-tokens.md:11-16 no
  longer says hermes-dashboard follows all four rules, and it says where the
  rules came from. oidc.tf backs up the new text.
