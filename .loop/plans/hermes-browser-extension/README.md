---
type: plan
title: 'Plan: hermes-browser-extension'
description: "The operator lets Hermes work in a Chrome profile of their own, through a pinned extension that connects over HTTPS, and a browser chat can use the browser tools only."
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:45:16+00:00'
slug: hermes-browser-extension
epic: null
depends_on:
- hermes-market-plugins
priority: null
schema_version: '2.0'
---

# hermes-browser-extension

Relayed from: none

## Intent

On 2027-01-01 the operator said yes to `hermes-browser-extension`, used in a Chrome profile of its own. It works when the
operator attaches a tab in that profile, asks for something in the extension's panel, and Hermes reads the page and clicks in
it over HTTPS. Hermes's own `browser` toolset stays off.

**Hermes's side.** The job's setup script fetches the extension's repository at commit
`a12b6f412fa40fd5676683689f7a3641a480866b`, checks the archive's SHA-256
(`51e521493e0e558ee9abc8c766b61c31b2019d6b354716806a09de3bee4064ca`), and copies its folder `companion-plugin` to Hermes's
plugins. This is the pattern of `hermes-market-plugins`, so this ticket waits for it. When the download fails, the last copy
stays. `API_SERVER_CORS_ORIGINS` names the extension's one id, from a Terraform variable, because Hermes refuses the
live connection without it. It never holds `*`.

**The route.** `https://hermes-api.lab.orangecluster.nl` goes through HAProxy straight to port 8642 on the Mac. The ssh
tunnel to radxa is not needed: the API already listens on the network, and pf already admits HAProxy's node to 8642, as it
does for the dashboard on 9119.

- **Who can reach it:** every device on the home network or on Tailscale's route to it, like the other names of the edge.
  The internet cannot.
- **How it is authenticated:** by Hermes's `API_SERVER_KEY`, 32 random bytes that Terraform makes and Vault keeps. The live
  connection uses a ticket that works once, for 30 seconds, and that only the key can get.
- **What it passes on:** only the paths the extension needs. HAProxy refuses the others, among them scheduled jobs
  (`/api/jobs`), other profiles (`/p/`), and the paths Hermes does not check with this key.

**The key.** The operator copies it from Vault into the extension. The extension keeps it unencrypted in that Chrome profile's
local storage. It does not expire. Whoever has it and reaches the route can talk to Hermes, and can read all chats of the main
profile, also Telegram chats that quote the operator's mail. Hermes 1.1.2 has no key with fewer rights. The how-to says how to
replace it when the computer is lost.

**What a web page can make Hermes do.** A page can hold text that tries to give Hermes orders. Today a chat through the API
gets Hermes's default tools: the shell, GitHub, scheduled jobs, memory and the cluster maintainer. So:

- A browser chat gets the plugin's tools only. `platform_toolsets` lists them for `api_server`, and our hook refuses every other
  tool there, because Hermes turns on a new plugin's tools by itself. The Mac's tools stay refused.
- The hook also refuses the plugin's tools in every other chat and in jobs. So no chat has both the browser and the Mac's tools.
- The extension asks the operator before a click, typing or a new address. The how-to keeps its YOLO mode off, and says to sign
  in to nothing in that profile that Hermes may not touch.

What remains: Hermes reads an attached tab without asking. Hermes puts its saved notes about the operator in the prompt of a
browser chat too, so a page could try to get them into an address that the operator then approves.

**The browser's side.** A deploy cannot install an extension, so a how-to does. It downloads the Chromium build of release
0.5.0, made from the same commit, checks its SHA-256
(`af25f7866d0e0d039f03fa223c606b885064b2fe4f88420a9b967f78fe2b01ff`), and loads the folder in a new Chrome profile. Chrome
does not update an extension loaded this way. Chrome derives its id from the folder's path, so the how-to fixes the path.

Not in this ticket: background tabs, which the plugin refuses over the network, other browsers than Chrome, and a second
Hermes for the browser alone.

The choice to put this API on the edge, and to give its chats only the browser, gets a decision record.

## Problems

- P1: Hermes cannot see or use a tab in a browser of the operator.
- P2: No HTTPS route leads to Hermes's API, and the extension needs one to control a tab.
- P3: A chat through Hermes's API gets the shell, GitHub, scheduled jobs and memory, so text on a web page could use them.
- P4: The deploy cannot install an extension in the operator's Chrome.

## Goals

- G1: Hermes works in the tabs that the operator attaches, in a Chrome profile of their own.
- G2: A web page that Hermes reads there can reach no tool but those for the browser.

## Outcomes

### O1: Hermes reads and clicks in a tab that the operator attached
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3, O4
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services.tf`, `deployments/applications/variables.tf`, `cli/tests/test_hermes_asks_diagnostician.py`, `.okf/components/hermes.md`
- checked by: tests of the setup script with a good, a changed and a missing archive, and live, the operator attaches a tab and Hermes reads it and clicks once after Approve once
- seen by: operator

### O2: hermes-api.lab.orangecluster.nl passes the extension's paths to Hermes's API and refuses the rest
- kind: support
- goal: G1
- fixes: P2
- needs: O3
- touches: `deployments/infrastructure/services/haproxy.hcl`, `docs/reference/edge-routes.md`, `cli/tests/test_hermes_on_macbook.py`
- checked by: a test that runs HAProxy's rules on allowed and refused paths, and live calls without a key, with a wrong key and to `/api/jobs`, which are all refused
- seen by: calling code

### O3: A browser chat can call only the browser tools, and no other chat or job can call those
- kind: support
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`, `deployments/applications/services/hermes/mac_tools_guard.yaml`, `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_mac_tools.py`
- checked by: a test that calls the hook from the API, Telegram, email, A2A and a job, also through `tool_call`, and a live tool list of an API chat
- seen by: operator

### O4: A how-to installs the pinned extension in a Chrome profile of its own and connects it
- kind: support
- goal: G1
- fixes: P4
- needs: O2
- touches: `new:docs/how-to/let-hermes-use-a-chrome-profile.md`
- checked by: `kmctl check`, a test that its commit and the jobspec's match, and the operator follows it once
- seen by: operator

## Could invalidate this plan

- R1: The extension 0.5.0 and its plugin do not work with Hermes 1.1.2. Its authors checked Hermes 1.0.6 to 1.1.1 only. The
  plugin was copied and not installed, and it adds its own paths to the API. Waiting for a spike.
  Settled on Linux (spike:hermes-browser-extension/1). An approval expires after 28 s, and Chrome's id for the
  extension follows from its folder's real path, so the how-to fixes the folder.
- R2: Streamed answers or the live connection (a WebSocket) do not survive HAProxy, or the extension needs paths that the route
  must refuse. Waiting for a spike.
  Settled for chatting, reading and clicking (spike:hermes-browser-extension/2), which lists the paths the extension
  asks for. The route must answer 404 to POST `/v1/browser-control/register`, because only then does the extension go on
  to the plugin's own path. The final list of paths needs its own test.
- R3: The API cannot be exposed safely enough with this one key. Someone without the key gets past the check, or a chat through
  the API gets the rights of a Telegram chat by continuing it. Waiting for a spike, and for the operator on what the key opens.
- R4: A page can still reach other tools. The list for `api_server` or the hook misses a way, such as `tool_call`, a command in
  the chat or a subagent. Waiting for a spike.
