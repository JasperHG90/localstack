---
type: spike
title: Spike hermes-market-plugins/4
description: Do inbox and market-desk, copied from the GitHub archive of hermes-labs-plugins at a pinned commit, load in Hermes 1.1.2, is the archive's SHA-256 the same on two downloads, and how does Hermes Desktop install only a plugin's desktop half?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:20:54+00:00'
slug: hermes-market-plugins
n: 4
outcome_written: true
---

# Spike hermes-market-plugins/4

Do inbox and market-desk, copied from the GitHub archive of hermes-labs-plugins at a pinned commit, load in Hermes 1.1.2, is the archive's SHA-256 the same on two downloads, and how does Hermes Desktop install only a plugin's desktop half?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py remote_r4.py
```

## Outcome

The changed claim for the server holds: `inbox` and `market-desk`, copied from the pinned archive, load in Hermes 1.1.2 on the Mac. This settles risk 1 for outcome O1.

- **Archive, run.** `https://github.com/NousResearch/hermes-labs-plugins/archive/114e41d364297704c6da20bb7ca611fed70fe5d2.tar.gz` downloaded twice on the Mac: 12,802,720 bytes, SHA-256 `4a59e5e9dc0957df648afeabc14290063463257ffebc842db4de3281271971f8` both times. The downloads were seconds apart, so this does not show that GitHub keeps these bytes for good.
- **Loading, run.** Both are `enabled` in `hermes plugins list` and load without errors, next to `mac_tools_guard`. The six `market_*` tools register and `market_board` runs. `/inbox` and `hermes inbox` answer. The page's API answers 200 on the dashboard. `slop-sans` is not on the server.
- **Pages in Hermes Desktop, read and not run** (source of 1.1.2). The link `hermes://plugin-desktop/install?repo=NousResearch/hermes-labs-plugins/slop-sans` (or `/market-desk`) installs only the desktop half and asks for confirmation. It installs nothing on the server, but **it cannot take a commit**: the dialog shows "Latest commit" and no pin field. A commit in a GitHub `tree/` address is ignored. The page is then off until its Desktop switch in Plugins is turned on.
- **The route for a given commit, read and not run:** save that commit's `<plugin>/desktop/plugin.js` as `desktop-plugins/<plugin>/plugin.js` in the Hermes home of the computer with Hermes Desktop. The app loads it from there, on by default, and the server is not involved. A newer commit means replacing the file.

Limits: Hermes Desktop was not run, so O3 is not proven until someone follows it once. A hand-copied `market-desk` page should show as a separate row in Plugins.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/driver.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/common.py`, which the command used
- `files/remote_r4.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/remote_r4.py`, which the command used
