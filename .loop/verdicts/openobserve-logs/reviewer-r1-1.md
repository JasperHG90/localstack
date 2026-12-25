---
type: verdict
title: 'Verdict: openobserve-logs reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-logs: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T10:15:48+00:00'
slug: openobserve-logs
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. Both log sources keep their labels and still forward to an unchanged `loki.write "default"`. Each source also feeds its own receiver, then a batch processor (5s, max 2000), then an OTLP/HTTP exporter that sets its stream-name header, reuses the trace auth handler, retries for 15m and queues 1000 batches. Journald `max_age` is 1h and no `tail_from_end` was added. OpenObserve's memory is now 1536 with a `###` comment explaining why. I re-ran the stamp and it is green. The tests check what each command row's `fails_when` describes. Two findings remain, both about docs and neither blocking: the C4 observability diagram does not show the new log flow, and a few small text slips.

## Checked

- Read the full `git diff` in the worktree (uncommitted against main) and the changed regions of alloy.hcl, openobserve.hcl, test_alloy.py and test_openobserve.py.
- `gate_stamp openobserve-logs`: green. Fingerprint 1409d1a7…; pre_commit and cli_tests exit 0; r1 has 3 tests, r2 9, r3 5, r4 1456 (it also runs kmctl check), r8 1, all passing.
- r1: `test_openobserve_log_sources_forward_to_loki_write_and_own_stream` finds each source by its exact label through `_block`, which fails on zero or several matches, so a rename fails the test. It asserts the `forward_to` set equals {loki.write.default.receiver, otelcol.receiver.loki.<stream>.receiver}. `test_openobserve_loki_write_is_unchanged` compares the body against a literal, and I confirmed that literal matches main's block (`git show main:` lines 88-92).
- r2: each test checks the receiver's output goes to its own batch, then timeout 5s, send_batch_max_size 2000, then the batch's output goes to its own exporter. The exporter tests check the endpoint, that the header dict equals exactly {stream-name: <stream>}, max_elapsed_time 15m and queue_size 1000. A further test checks there is one exporter per stream name, which covers two streams sharing a name.
- r3: the auth tests check that the handler is the shared `otelcol.auth.basic.openobserve.handler` and that its password is `local.file.openobserve_token.content`. Further tests check for no `o2oi_`, `password = "` or Authorization literal anywhere in the jobspec, that max_age is "1h" in the journal source, and that `tail_from_end` is absent.
- r8: the test checks that the `resources` block inside `task "openobserve"` has exactly one memory value, 1536.
- r5, r6, r7, r9 and r10 come after the apply and were not run, as the briefing says.
- Labels to columns: the journal relabel rules produce unit, nodename and level, and the file relabel produces alloc_id, task and stream. These match the column lists in monitoring.md and spike 1's report.
- Comments: the new `//` comments in alloy.hcl record reasons the code cannot state, so they meet the minimal-comments rule. Editing the comment in the openobserve.hcl jobspec costs nothing extra, because the memory change re-registers the job anyway.
- Docs: observability-pipeline.md, openobserve.md, orangepi4a.md (680 - 512 ≈ 170 MB is right), summary.md, the how-to and monitoring.md agree with the code. I grepped `.okf/architecture/` for Alloy and OpenObserve, which led to f1.
- No client data in the diff.

## Findings

- f1 (docs, non-blocking): `.okf/architecture/cluster-c4/observability.drawio`, which calls itself "As built", and its prose in `cluster-c4.md` (lines 74-81) still show Alloy sending only traces to OpenObserve, and OpenObserve as "Stores traces and metrics". CLAUDE.md duty 3 says to keep architecture matching the code. The fix is a "Pushes logs to [OTLP/HTTP, ingest-only token]" edge from Alloy to OpenObserve, adding logs to the OpenObserve box, and one sentence in the page.
- f2 (nit, non-blocking): the description of `openobserve.md` still lists only the tokens "Alloy sends traces" with, and the description of `monitoring.md` does not mention logs in OpenObserve. `openobserve.md:345` was rewrapped past 80 characters. The new sentence in `observability-pipeline.md` ("…re-ships everything, so `cli/tests/test_alloy.py` pins both labels") chains two "so" clauses.

## Notes

orangepi4a.md line 76 still lists "openobserve 500 MHz and 1024 MB" in the history of what was reserved. The new sentence after it gives the raise, so the line reads as history and I left it alone.
