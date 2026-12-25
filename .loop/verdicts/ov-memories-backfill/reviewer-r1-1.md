---
type: verdict
title: 'Verdict: ov-memories-backfill reviewer round 1'
description: 'reviewer verdict for round 1 of ov-memories-backfill: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T14:08:06+00:00'
slug: ov-memories-backfill
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The backfill does what the plan asks. It reads the `.okf/` Markdown under one prefix and leaves out `index.md` and every other file. It groups the files by top-level folder and chunks them at 70 KB with the push path's shared chunker. It backs up the memory tree before the first session and refuses to send if the backup fails. It keys each chunk with a NUL-led record key that catch-up's prune cannot reach. The push-path refactor keeps push behavior the same. Every gate and command row is green on my own stamp. r6, the live run, has not happened, so it is judged from the code only and is unverified live.

## Checked

- gate_stamp ov-memories-backfill came back green, fingerprint d3c8a10d…f983. pre_commit, cli_tests, r1, r2, r3, r4, r5 and r7 all passed, none from cache.
- I read all of backfill.go and backfill_test.go, the push.go refactor, the OpenViking.Read addition, the main.go subcommand wiring, the fake's content/read, and the tag bump in both roots. The diff's `.loop/` deletions only reflect main having moved on and are not part of the change.
- push.go refactor: `chunkMessages` and `addedFileMessage` are pulled out unchanged. `sendChunk` now takes a session-namer, and the push caller passes `pushSession(sha, i, attempt)`, so push session ids stay the same. r5 passes.
- Prune safety: `prune` drops only record keys with `strings.HasPrefix(key, prefix)`. Backfill keys start with `\x00backfill/`, so prune never sees them. `SendPushes` skips them because `pushSHA` does not match. r4 runs a real CatchUp between the runs and asserts the backfill keys did not change.
- Resume logic: the entry, with its session id, is saved before `sendChunk`. `sendChunk` asks `CommitTask` before it opens a session, and `sendSession` sends only the messages a session lacks. A waitTask timeout keeps the task and only polls again. A failed task moves to attempt+1 and is saved. r4 cuts the run mid-session and asserts one create per session and no duplicate messages. `TestBackfillFailedTaskRetries` covers the attempt bump and that a rerun picks up at the sixth attempt.
- Backup: `os.Mkdir` refuses a folder that already exists. A memory folder OpenViking does not list is refused, so a missing folder cannot pass as an empty one. The listed URI is checked against the memory root and `filepath.IsLocal`. I checked `raw=true` against the cached OpenViking 0.5.6 wheel: `openviking/server/routers/content.py` `read` takes `raw` and calls `fs.read` with `limit=-1` by default, so the backup reads the whole file without the field cleanup. r3 asserts the last memory read comes before the first session request, and that no session or record entry exists after each of three backup failures.
- Eval rows against their fails_when:
  - r1 asserts per-group sessions, the exact policy, the framing, whole-text messages with URIs, one commit after the messages, and that the png and txt files, docs/ and index.md are absent.
  - r2 asserts the cap holds except for a lone file, every file is sent once, the components group is split into at least 3 sessions, no session opens while a task runs, and at most one request is in flight.
  - r3 and r4 are as above. r4 also asserts no DELETE request.
- Deployment assumptions:
  - The task is named `consumer`.
  - The image is `FROM scratch`, with the binary at `/ov-sync-consumer`, and runs as root, so `/alloc/data` is writable.
  - Every setting comes from the `env` block or a file path, so `podman exec` should inherit it.
  - `stream.EnsureRecord` uses the same KV config as the consumer.
  - `.okf/log.md` exists, as the component page says.
- Docs: the README and the component page describe the subcommand, the order of steps, the key shape, the per-run try cap, the backup location and how to fetch it, and the 128 MB shared limit. They match the code. The component's sources list now names backfill.go, and its test table lists the five new tests.
- r6 (judgment) is unverified live. From the code, a second run with unchanged files finds every chunk delivered and creates no session, and r4 shows this against the fake. Three things are still unchecked on the cluster: `nomad alloc exec` under the podman driver, and whether OpenViking writes the extracted entity memories under `viking://user/jasper/memories` for this identity.

## Findings

None.

## Notes

- The five-try cap is per run, so an operator rerun can send a chunk more than five times in total. `retryAfter` puts a five-send limit on the consumer's automatic retries, but here each rerun is a manual act and the docs say "per run". I accept that.
- A file changed between runs changes its chunk's hash, so the whole chunk goes again, and a file added to a group can shift the chunk boundaries after it. The component page documents this. It only matters if the backfill is run again much later.
- The README says "It first copies the user's memory tree". The code reads the bucket before the backup, but nothing is sent before the backup, so the statement holds for sending.
