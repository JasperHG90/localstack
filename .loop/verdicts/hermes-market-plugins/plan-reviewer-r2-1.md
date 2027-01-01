---
type: verdict
title: 'Verdict: hermes-market-plugins plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-market-plugins: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T19:23:57+00:00'
slug: hermes-market-plugins
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

p1 is closed, and I found no new risk that could break the plan. Two details of the setup step, in the notes, matter when the how-to is written.

## Checked

Read, not run: the whole revised plan, and the setup form in `market-desk/desktop/plugin.js` at the pinned commit against what the plan now says about Install.

- The Intent says who starts the build, when to repeat it and why the deploy does not do it. P4 and O4 match that, and O4 needs O1, which is right.
- O4's check, a live `market_data` price, fails when the environment is missing. That was the gap in round 1.
- O1, O2 and O3 and the three listed risks are unchanged, so my round 1 checks of them still stand.

## Findings

**p1** is resolved. An outcome now owns the build and its check shows that the data tools work.

## Notes

Not findings, because neither breaks an outcome of this ticket. Both are for the how-to:

- **The page cannot repeat the build.** Its form calls `/install` only while the plugin reports that it is not ready. After a lock file change the old environment still counts as ready, so the button says Save and builds nothing. The Intent offers Install or the command for both cases, but only `hermes market-desk setup` works for the repeat.
- **The page asks for the SEC address before it installs.** The field is required, and the page's views stay off without an address. An operator who wants prices only, without an address, has to use the command and ask in chat.

The command also needs `HERMES_HOME=/opt/data` in a terminal on the Mac, as the existing how-to for the Mac's apps does. Otherwise it may build in another Hermes folder.
