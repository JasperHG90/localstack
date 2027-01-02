---
type: verdict
title: 'Verdict: hermes-forage reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-forage: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T02:38:30+00:00'
slug: hermes-forage
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

The last open finding is fixed. Nothing is left to change.

## Checked

- I read the bullet in `.okf/components/hermes.md` against `_fetch_with_rescue` and `_backend_failed_whole_batch` in Hermes 1.1.2, which I read in the earlier rounds. It matches them.
- I ran no tests this round, because the dispatcher reports a change of text only and a green stamp. I did not check the stamp.

## Findings

- **f1**: resolved in round 2.
- **f2**: resolved in round 2.
- **f3**: resolved in round 2.
- **f4**: resolved. The bullet now says "One failed page among others stays an error", and no longer promises that a page with an HTTP error stays in the lab.

## Notes

The first deploy still has to show the real image started by Nomad on the Mac.
