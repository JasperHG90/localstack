---
type: verdict
title: 'Verdict: mac-tools-window reviewer round 1'
description: 'reviewer verdict for round 1 of mac-tools-window: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T11:16:45+00:00'
slug: mac-tools-window
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks, and I found no defect that blocks it. Opening the app asks macOS for nothing, Signal's Keychain item is read only from its button, and the new arguments give another process nothing it did not have. Three small things need a plain fix: two in the user page and one silent failure in the window.

## Checked

- **Gates.** `gate_stamp` is green on fingerprint b7867027: `pre_commit`, `cli_tests` and rows r1 to r12, none cached.
- **Rows r1 to r12.** I read each test against its `fails_when`. They assert the behavior. r7 to r10 read the Swift source as text, as the rows say, so they do not run it.
- **Rows r13 to r15, by judgment.** I read spike 5's README, its output and its scripts. The source hashes of the Mac and the worktree match. The output has the front app, the states beside the `permissions` tool, 33 tools before the window, the four permissions before, during and after it, no Dock icon during the Maps call, the counts, and the certificate beside openssl. Accepted. The buttons `Ask macOS`, `Open Settings`, `Copy the secret` and `Copy the command` were not pressed, and the record says why.
- **The two differences.** Keeping `LSUIElement` is right: r7 requires it, and the record shows the window in front with it. The live record in spike 5 instead of the plan folder is fine, because the content is what the rows ask for.
- **Another process.** `MacTools overview` and `MacTools shortcuts` only open the window. `server.py overview` run directly has the caller's own permissions and prints no secret. Before this change, starting the app without arguments asked for everything and read the Keychain. Now that takes a press.
- **Asking without a press.** Launch and focus reach only status calls, `automation` with `asking` false, a folder listing, and the two server questions. None of them starts Mail or Spotify.
- **States and threads.** `write only` for Calendar becomes `refused` with a Settings button. Published values change only on the main queue, and readings run one at a time on their own queue. `telegram.json` is written only after a sign-in succeeds, so a first sign-in that stops halfway does not read as `set up`.
- **Pages.** I read the whole how-to and the section on the Mac's apps in `hermes.md` against the code.

## Findings

- **f1** (docs, not blocking): Step 2 leaves out the restart macOS wants before Full Disk Access counts for an open app. The old app had quit by then, so this is new. This is from my knowledge of macOS. No spike covers it, because the permission was already given.
- **f2** (design, not blocking): a failed `Copy the secret` shows nothing, and a failed re-copy still looks fine, because `since` shows only the day the old file was written.
- **f3** (docs, not blocking): Step 7's advice does not work for a permission that was never asked, and differs from what the tools now say.

## Notes

These ask for nothing.

- `NSApplication.delegate` is weak, and `showWindow` holds the delegate only in a local. The live run shows that it survives in the `-O` build.
- When Shortcuts hangs, one reading can take 30 seconds, and a new permission state waits behind it.
- The app has no main menu, so the usual keys to quit or close probably do nothing. The close button works.
