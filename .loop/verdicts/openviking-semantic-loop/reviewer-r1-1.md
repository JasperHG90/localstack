---
type: verdict
title: 'Verdict: openviking-semantic-loop reviewer round 1'
description: 'reviewer verdict for round 1 of openviking-semantic-loop: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T11:56:39+00:00'
slug: openviking-semantic-loop
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change itself is correct. The patch applies cleanly to the real 0.5.6
package and hits the two timeout-0 sidecar lock calls (:583 and :852). The API
accepts `timeout_secs`. The built image runs the patched code and does not
carry `patch` or the patch file. `vlm.max_retries` is a real, typed
VLMConfig field that the retry wrapper uses. The one blocking problem is the
r1 test: its Dockerfile check matches from the first RUN in the file, so it
passes on three mutants that r1's fails_when says must fail (f1).

## Checked

- Gates: I re-ran `loopctl gate stamp` from the worktree. Result: pass on
  pre_commit, cli_tests and eval rows r1 to r4, then "stamp green:
  d7900323f7ac4803551d8f07c15a25f6a9f486fe78f80ce4d746a65f5e4a007d".
- The patch against the real package
  (/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ov1/pkg). On a copy,
  `patch -p1 --dry-run` and then `patch -p1` apply cleanly, the result parses,
  and SIDECAR_LOCK_TIMEOUT_SECS sits at :43 and is used at :589 and :860.
  `AsyncAGFSClient.pathlock_acquire_exact_batch(paths, timeout_secs=0.0, ...)`
  (pyagfs/async_client.py:427) passes the value through to the batch acquire,
  and `viking_fs._async_agfs` is that client. Upstream already uses 30 s lock
  waits elsewhere (privacy/service.py:177). The third call, at :745, already
  takes `lock_timeout_secs`, so leaving it alone is correct.
- The Dockerfile step: everything is chained with `&&`, and apt lists, the
  `patch` binary and /tmp/keep-paid-results.patch are removed in the same
  layer. A failed hunk fails the build. I ran `just verify` on the local
  v0.5.6-2 image and it printed "sidecar lock wait 30.0 s on 2 calls". Inside
  the image, `command -v patch` finds nothing and the patch file is gone.
- The config: `max_retries: int = Field(default=3)` is at
  openviking_cli/utils/config/vlm_config.py:171, and RetryVLM reads it through
  effective_max_retries. The only override is model_retry_scope(0) on search
  paths, which does not touch semantic jobs. The integer survives
  jsondecode/jsonencode in services.tf:450. scripts/check_openviking_config.py
  does not check retries and needs no change.
- Eval rows. In r1, the patch test (two removed pathlock lines, two added
  timeout_secs lines), the max_retries test and the tag test assert their
  clauses. The Dockerfile test does not (f1). r2 to r4 pass in the stamp. r5
  is a judgment row: I ran `just verify` myself as described above, and the
  post-deploy Requeued and Bifrost check is still due after apply.
- Consistency: the README row, the README `just verify` comment and the .okf
  component paragraph match the code. The .okf page already lists the
  Dockerfile, justfile, README and ov.conf.json as sources. The Dockerfile
  comment and the in-patch comment give a reason the code cannot state, so
  they meet minimal-comments.

## Findings

- f1 (blocking, test-mismatch): test_dockerfile_applies_the_patch_and_fails_when_it_does_not_fit
  matches from the first RUN in the Dockerfile, so it passes when the patch is
  only dry-run, when the cd into site-packages is gone, or when the steps use
  ';'. All three were confirmed by mutation, and each is an r1 fails_when
  clause.

## Notes

The dry run before the real apply is belt and braces: `&&` alone would fail
the build on a bad hunk. It is harmless and documented, so it is not a
finding.
