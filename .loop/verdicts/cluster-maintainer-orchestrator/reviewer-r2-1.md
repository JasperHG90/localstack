---
type: verdict
title: 'Verdict: cluster-maintainer-orchestrator reviewer round 2'
description: 'reviewer verdict for round 2 of cluster-maintainer-orchestrator: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T23:18:47+00:00'
slug: cluster-maintainer-orchestrator
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All four findings are fixed, and I found nothing that the fixes broke. The attack from round 1 now fails on the running stack.

## Checked

- `gate_stamp`: green, fingerprint 2d01cf80fa7f. Both gates and all 17 command rows passed.
- There was no tree of round 1 to compare with, so I read the parts the fixes touch in full: `_credentials` and `ask` in the justfile, `cmd/fakes/main.go`, `orchestrator.go` and its tests, the `Forbidden` lists, `programs_test.go`, `local_test.py` and the README.
- The attack, on a copy of the stack that started from the old layout with one shared operator token. I sent free text to the maintainer with every credential in the orchestrator's and the diagnostician's folders.
- `go test -race` on `internal/orchestrator` passes. `internal/maintainer` shows no race. Its one failure there is the pin test, which needs the repository around the copy.
- Mutations in a copy, all caught: no time kept for the answer, a missed check not recorded, a missed check never cleared, and the maintainer's list without the two new names.

## Findings

**f1** resolved. `_credentials` makes one token per caller and agent, and also replaces the old shared one in the agents' files. Of the eight credentials I tried, seven got 401. The eighth, the orchestrator's own maintainer token, got `TASK_STATE_REJECTED`. The operator's own token still works, and so does `just ask`. `TestNoAgentHoldsAnotherCallersToken` checks the same for each pair of agents, and the README tells whoever deploys this.

**f2** resolved. `Check` logs an error and keeps the reason, `maintainer_result` adds it, and a scheduled check that starts clears it. The README says that the check is skipped until the next week in each case.

**f3** resolved. Both `Forbidden` lists hold `DIAGNOSTICIAN_TOKEN_FILE` and `MAINTAINER_TOKEN_FILE`, with a test for each program.

**f4** resolved. The scheduled orchestrator is now the one whose model the test watches, and `sent` is atomic. The slow diagnosis test fails after 5 seconds when the limit is wrong, which also closes the gap I had on r7 in round 1.

## Notes

- When the maintainer cannot be reached at the time of the question and it had work before, `maintainer_result` returns only that error and not the missed check. The next answer that gets through names it.
- A check that the operator starts by hand does not clear the note about the missed one. It stays true, and goes with the next scheduled check that starts.
