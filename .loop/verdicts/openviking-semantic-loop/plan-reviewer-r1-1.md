---
type: verdict
title: 'Verdict: openviking-semantic-loop plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openviking-semantic-loop: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T11:45:49+00:00'
slug: openviking-semantic-loop
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 2 settles R1 with evidence: the patch applies with
`patch -p1 --dry-run` then `patch -p1` in the image's site-packages, it imports,
and both lock sites pass `timeout_secs=30.0`. `vlm.max_retries` is a real key in
0.5.6, and the repo's config hook does not block it. The one problem is a
facts-vs-prose mismatch: the tag move breaks an existing test that O1's touches
do not name.

## Checked

- Spikes 1 and 2: their READMEs, stdout, run.json and the patch in files/.
  Spike 2's build log shows the dry run and the real apply chained with `&&`,
  and check_patch.py prints `both sites wait 30 s: True`. That answers R1.
- In the v0.5.6-1 image: `VLMConfig.max_retries: int = Field(default=3)` is at
  `openviking_cli/utils/config/vlm_config.py:171`. `retry_vlm.py` retries through
  `effective_max_retries(self.max_retries)`, and `openai_vlm.py:70` sets the SDK's
  own `max_retries=0`, so this key is the only retry layer.
- `scripts/check_openviking_config.py` checks vlm model, reasoning_effort and
  api_base only. It has no allow-list for vlm keys, so `max_retries` passes the
  `openviking-config` hook.
- Starvation: semantic concurrency is `vlm.max_concurrent`
  (`service/core.py:516` sets max_concurrent_semantic), which is 4 here.
  `pathlock_acquire_batch` awaits a Rust async future (`pyagfs/async_client.py`),
  so a wait does not block the event loop. At worst all 4 slots sit in a lock
  wait for up to 30 s and then fail as they do today. The spike's deadlock
  reading (a waiter at :581 owns no lease when it acquires, and holders take
  nothing else) agrees with the code. The cost is slower throughput, not a
  stall.
- Patch vs ov_ext monkeypatch: the patch fits better. A monkeypatch in ov_ext
  needs a release in the other repo and a pin bump. It would also have to copy
  two long functions from abstract_overview.py, or wrap
  `pathlock_acquire_exact_batch` for every caller, which would change
  content_write.py:791 and the memory paths too. With `--dry-run` before the
  apply, a moved base fails the build loudly. A monkeypatch that stops
  matching after a base bump would fail silently.
- The spike built FROM v0.5.6-1, but Dockerfile.openviking builds FROM upstream
  v0.5.6. Its layers install only ov-postgres, ov-ext (both `--no-deps`) and
  psycopg, none of which touch `openviking/`, so the patch target is the same
  file. The image runs as root, so `apt-get` works.
- 2.0 facts: one problem, one goal and one behaviour outcome match the prose.
  The justfile is in touches for `just verify`. Grepping for `v0.5.6-1` found
  only services.tf and cli/tests/test_openviking_version.py.

## Findings

- p1: test_openviking_version.py pins the old v0.5.6-1 tag and is missing from
  O1's touches. The plan's own tag move breaks it, so the touches and the
  prose disagree.

## Notes

- The success signal "Requeued stays at 0 or grows only on circuit-breaker
  opens" is slightly too strict. A handoff lease reacquire
  (`semantic_lock.py`, `adopt_or_reacquire`) can still raise
  LockAcquisitionError before any model call. A real 30 s timeout can too,
  for example behind a recursive job's tree lease held across its VLM calls,
  which spike 2 names as a limit. Neither loses paid work in a way the patch
  could fix. r5 is a judgment row, so read Requeued together with the Bifrost
  prompt counts rather than as a hard zero.
