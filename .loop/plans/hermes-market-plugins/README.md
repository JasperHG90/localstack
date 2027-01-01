---
type: plan
title: 'Plan: hermes-market-plugins'
description: "Hermes gets inbox and market-desk from a pinned commit at every deploy, and a how-to adds the pages of market-desk and slop-sans to Hermes Desktop."
tags:
- plan
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:07:58+00:00'
slug: hermes-market-plugins
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# hermes-market-plugins

Relayed from: none

## Intent

On 2027-01-01 the operator asked for three plugins of NousResearch/hermes-labs-plugins: `inbox`, `slop-sans` and
`market-desk`. An install from Hermes Desktop does not last, because every deploy writes `config.yaml` from git, and
that file says which plugins are on.

The job's setup script fetches the repository at commit `114e41d364297704c6da20bb7ca611fed70fe5d2`, checks the
archive's SHA-256, and copies `inbox` and `market-desk` to Hermes's plugins. `config.yaml` turns them on. When the download
fails, the copies of the last deploy stay and Hermes still starts.

- `inbox` adds `/inbox`: failed jobs, stuck work and what runs next. It opens the databases read-only.
- `market-desk` adds prices, SEC filings and a board. Its data tools need an environment, about 2.5 GB with its downloads, which Hermes's
  own package manager builds from the plugin's lock file. Nothing starts that by itself, and until then most of its tools
  answer "not installed yet". The operator starts it once, with Install on the plugin's page or
  `hermes market-desk setup`, and again when a new commit changes the plugin's lock file: until then Hermes keeps the old
  environment. The deploy does not build it, because a failed build would stop Hermes from starting.

`slop-sans`, a font, and the page of `market-desk` belong to Hermes Desktop, which reads them from the computer it runs on.
A deploy cannot put them there (spike:hermes-market-plugins/1). So a how-to says how to install both on a computer with
Hermes Desktop, and again when that commit changes. It saves each page's one file, `plugin.js` of the same commit, in
`desktop-plugins` of that computer's Hermes folder and checks its SHA-256. Hermes Desktop's own install link takes the
latest commit only.

`market_add_file` of `market-desk` reads a document from any path on the Mac, in the process that holds Hermes's tokens.
The model's own file tools work in the sandbox only (ADR 0066). So a hook of ours refuses that tool for every session.
The operator can still add a file on the page in Hermes Desktop, which does not use the tool.

The SEC asks for a contact address. The operator chooses it, and it is not in git, because this repository is public.
Until it is set, prices work and filings are refused. A file the operator adds on the page can be searched by every
session that has the tools of `market-desk`, scheduled jobs and other agents included, and the how-to says so.

## Problems

- P1: A plugin the operator installs is off again after the next deploy.
- P3: The deploy cannot add the pages of `slop-sans` and `market-desk` to Hermes Desktop.
- P4: The data tools of `market-desk` do not work until someone builds their environment.
- P2: `market_add_file` lets the model read the Mac's documents outside the sandbox.

## Goals

- G1: The three plugins work, and still do after a deploy and a reboot.
- G2: The model reads no file of the Mac through them.

## Outcomes

### O1: inbox and market-desk are on after every deploy, at the pinned commit
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_asks_diagnostician.py`, `.okf/components/hermes.md`
- checked by: tests of the setup script with a good, a changed and a missing archive, and a live `hermes plugins list` after a second deploy
- seen by: operator

### O2: Hermes refuses market_add_file in every session
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`
- checked by: a test that calls the hook for a chat, a scheduled job and another agent's task
- seen by: operator

### O3: A how-to puts slop-sans and the page of market-desk in Hermes Desktop
- kind: support
- goal: G1
- fixes: P3
- needs: O1
- touches: `new:docs/how-to/add-plugin-pages-to-hermes-desktop.md`
- checked by: `kmctl check`, and the operator follows it once on their computer
- seen by: operator

### O4: market-desk answers with a price on the live Hermes
- kind: support
- goal: G1
- fixes: P4
- needs: O1
- touches: `new:docs/how-to/add-plugin-pages-to-hermes-desktop.md`
- checked by: the operator runs the setup step of the how-to once, and then a live `market_data` call returns a price
- seen by: operator

## Could invalidate this plan

- R1: Hermes 1.1.2 does not load plugins that were copied instead of installed. It does. It does not serve their pages to
  Hermes Desktop (spike:hermes-market-plugins/1), so O3 installs those on the computer itself. Settled for the server:
  `inbox` and `market-desk` load from the pinned archive (spike:hermes-market-plugins/4). O3 rests on Hermes's source,
  until the operator follows the how-to once.
- R2: The environment of `market-desk` cannot be built on the Intel Mac, or `security.allow_lazy_installs: false` stops it.
  Settled: it builds in 89 seconds with that setting (spike:hermes-market-plugins/2).
- R3: A hook cannot refuse another plugin's tool, or the tool can be reached another way, such as through `tool_call`.
  Settled: the hook refused all six ways tried (spike:hermes-market-plugins/3).
