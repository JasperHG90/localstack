---
type: spike
title: Spike hermes-market-plugins/1
description: Does Hermes 1.1.2 load plugins that were copied into its plugins folder, and does `hermes dashboard` serve the desktop half of slop-sans and market-desk to Hermes Desktop on another computer?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:17:29+00:00'
slug: hermes-market-plugins
n: 1
outcome_written: true
---

# Spike hermes-market-plugins/1

Does Hermes 1.1.2 load plugins that were copied into its plugins folder, and does `hermes dashboard` serve the desktop half of slop-sans and market-desk to Hermes Desktop on another computer?

The command exited 1:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py remote_r1.py
```

## Outcome

Half of the risk is real. Ran on the Mac with the installed Hermes 1.1.2, a scratch home and the lab's `config.yaml` without its gateway, MCP, memory and terminal parts.

- **Loading works.** Copied folders listed in `plugins.enabled` load without an install: `inbox`, `slop-sans`, `market-desk` and our `mac_tools_guard`, no errors. All six `market_*` tools register, `/inbox` answers, and `/api/plugins/market-desk/status` gives 200 on the dashboard.
- **The desktop half is not served.** As `hermes dashboard`, which is what the lab's job runs, `/api/desktop-plugins/root` gives 404. Only Hermes's browser app (`webapp`) serves it. As a control, that mode gave both `plugin.js` files, equal to the copies.
- From the source, not run: Hermes Desktop reads `desktop-plugins` from its own computer, and shows such a package as "unavailable (remote backend)". Its text says to use Install from Git with the Desktop target on that computer. A copied plugin reports no `installed_sha`, so the app's page would not follow the deployed commit.

This does not settle risk 1. It rules out that the deploy alone gives Hermes Desktop the font of `slop-sans` or the page of `market-desk`: each computer with Hermes Desktop needs its own install of the page. Hermes Desktop itself was not tested. The checks used an in-process client, without the lab's sign-in.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/driver.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/common.py`, which the command used
- `files/remote_r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/remote_r1.py`, which the command used
