---
type: verdict
title: 'Verdict: hermes-fixes-merge-conflicts reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-fixes-merge-conflicts: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T19:08:39+00:00'
slug: hermes-fixes-merge-conflicts
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what both outcomes ask, and I found nothing to fix. A conflict is counted like a failed check, null changes nothing, and the operator's comments get the eyes in and out of a run. O2, which no plan reviewer saw, fits the operator's words and the existing design.

## Checked

- Read the staged diff, and `github_ship.py` in full; the changed helper and its callers in `github_triage.py`; the route's prompt in `config.yaml`; ADR 0088; the changed doc sections.
- Gates: not stamped again, as the briefing asked. I ran `test_hermes_github_ship.py` and `test_hermes_github_triage.py`: 113 passed.
- r1, r2, r3, r5, r6: read each test against its `fails_when`, then broke the code in a scratch copy. Each of these six changes turned a fitting test red: null read as a conflict (r2), null forgetting the count (r2), the conflict kept after a comment (r3), no eyes during a run (r5), no memory of shown eyes (r5), a refused reaction not caught (r6). r1 I checked by reading only.
- r4: the test checks both phrases in Step 5, and the page says what the code does.
- `look()`: the 300-second and three-hour branches come before the new call, so an error there cannot block the limit. The per-row `except` keeps it from other pull requests, and `call` has a 20-second timeout.
- `follow()`: the update still needs the old `tries` and `seen` and the state `idle`, so two looks cannot both queue a run. A comment read during a run does not move `seen`, so the look after the run takes it up.
- The merge task: each run clones afresh, so `origin/BASE` is current.

## Findings

None.

## Notes

- Not proven here: that GitHub takes the App's reaction on all three kinds, and the push of a merge that brings in workflow files. The tests use a made-up GitHub. Look at both on the first real pull request.
- A pull request in the state `queued` gets no eyes until its run starts. That is normally seconds, and longer only while Hermes refuses the run, which the operator is told about.
- A comment on a pull request that was merged or closed during a run can get the eyes, and no run takes it up.
- `http.client` errors that are no `OSError` are not caught around the reaction. The look then fails, is logged and tries again a minute later, as for the other GitHub calls.
