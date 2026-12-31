---
type: verdict
title: 'Verdict: mac-tools-window plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mac-tools-window: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:37:13+00:00'
slug: mac-tools-window
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

No open risk could break the plan. The three findings of round 1 are resolved, and R1, R2 and R3 are settled by runs on the Mac.

## Checked

- Spike 4's script: it opens the app without `-n` while `serve` runs from the same copy. It fails unless a window process exists, MacTools is the front app, and `serve` still reports four allowed permissions after the window closes. It exits 0.
- Spike 4's `Info.plist` differs from the repository's only by the missing `LSUIElement`. `serve` was no app process without that mark, so Hermes's server adds no Dock icon.
- The facts against the Intent: all four parts of the window are in O1 or O2, each problem and goal is used, and `touches` now has `Info.plist` and both test files.

## Findings

- **p1**: resolved. O2 lists the shortcuts and the About part.
- **p2**: resolved. O2 is a behaviour that waits on O1, and G2 covers it.
- **p3**: resolved. The normal open, the front and the coexistence were all measured.

## Notes

Not findings, for the build:

- Spike 4 also put Finder in front first, while spike 3 had a Shortcuts dialog there. So the runs show that the window comes to the front without `LSUIElement`, but not that the mark alone was the cause.
- The spikes tried `serve` with the `permissions` tool only. Check that a Maps call, which uses MapKit in `MacTools call`, shows no Dock icon now that the mark is gone.
- The buttons that ask macOS are still untried, because every permission was given already.
