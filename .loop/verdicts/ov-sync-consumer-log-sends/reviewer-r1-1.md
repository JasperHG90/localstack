---
type: verdict
title: 'Verdict: ov-sync-consumer-log-sends reviewer round 1'
description: 'reviewer verdict for round 1 of ov-sync-consumer-log-sends: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T13:45:00+00:00'
slug: ov-sync-consumer-log-sends
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. Every OpenViking write, upload and
delete in the consumer goes through one of three wrappers, each logs one INFO
line with the uri on success, and a delete that hits a 404 logs nothing. The
test asserts the eval row's fails_when, and the stamp is green. One
non-blocking docs finding: the component page overstates what counting the
new lines tells you, because an upload stored despite an error logs a
different line without a `uri` field.

## Checked

- Gates: `loopctl gate stamp` in the worktree reported pass for pre_commit,
  cli_tests, eval-row r1 and eval-row r2; stamp green
  6943c54ce623ae34835249de8df5f2c6e14e6ee9b1673752b1b1bde44324f46d.
- Every call routed: the only methods on `OpenViking` that change state are
  Write, Upload and Delete. A grep of non-test Go for `c.OV.` finds only
  List and Walk outside the three wrappers. main.go builds the client and
  makes no calls itself.
- No double logging: each call site calls a wrapper once, and no caller logs
  the same success again. The old-copy delete before an upload logs a
  delete and then an upload line. That is two real changes, so it is correct.
- 404: `OpenViking.Delete` returns (false, nil) on errNotFound and
  (err == nil, err) otherwise, so a failed delete never logs. Both existing
  test call sites were updated for the new signature.
- Eval row r1: I read TestOpenVikingChangesLogged. It drives a write, an
  upload, a delete of a seeded file and a delete of a missing path through
  HandleEvent. It requires level=INFO, an exact `uri=` field match and exact
  counts of 1, 1, 1 and 0. In a copy of the tree I ran four mutants, and the
  test failed on each: 404 deletes logged, the upload line doubled, the write
  logged at DEBUG, and the uri dropped from the delete line. The full Go
  suite passes on the copy.
- The stored-anyway upload path: see f1. As behavior it is reasonable,
  because the wrapper cannot know the add stored the file, the existing INFO
  line fires, and its err text holds the uri.
- Docs: the openviking.go docstring for Delete matches the code. The new
  wrapper comment is accurate.

## Findings

- f1 (docs, non-blocking): `.okf/components/ov-sync-consumer.md` claims each
  change logs one of the three lines with its `uri` and that counting them
  counts what was sent. Stored-anyway uploads break that claim. The plain
  fix is to add `"uri", uri` to the 'add failed but OpenViking stored the
  file' line in `upload` and name that line in the bullet as the fourth
  change line. Softening the claim also works.
