---
type: verdict
title: 'Verdict: hermes-on-macbook reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-on-macbook: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T16:58:28+00:00'
slug: hermes-on-macbook
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1, f2 and f3 are fixed. f4 is fixed except for one sentence in devcontainer.md, which needs no second look from me. The fixes broke nothing I could find.

## Checked

- **Gates.** `gate_stamp hermes-on-macbook` is green on fingerprint 99265da6, both gates and every row with a command.
- **Proxy.** I ran my round 1 script against the new version. The cut Content-Length answer now ends at once with IncompleteRead. Normal, 4xx, chunked 5xx, 304, HEAD, cut chunked and POST answers behave as before.
- **gitconfig.** The empty `helper =` comes before ours. In round 1 `GIT_TRACE` on the Mac showed that this leaves only our helper.
- **New tests.** Both check the behavior: one reads a body that stops halfway, the other puts a stale helper ahead of ours and expects the refresher's token.
- **Pages.** I read the changed rows and sections, the diagram source and its PNG, and the `install_drawio` line. I did not run that recipe.

## Findings

- **f1**: resolved. `_relay` counts what it sent and sets `close_connection` when that is less than promised.
- **f2**: resolved in the gitconfig, which the hermes and dashboard tasks both use.
- **f3**: resolved. The "Still live" row names 8642, 9119 and 1934, and the step for going back says the rules return only if someone deleted them.
- **f4**: open for one sentence. The diagram, its PNG, the arm64 claim and the refresher's docstring are right now. In devcontainer.md, "Each reads its image tag out of `services.tf`" is still false for the Hermes image. Name it beside driftwatch as a recipe with its tag in its own justfile.
