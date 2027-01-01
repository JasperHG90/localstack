---
type: eval
title: 'Eval: hermes-has-kmctl'
description: 'Definition of done for hermes-has-kmctl: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T21:46:52+00:00'
slug: hermes-has-kmctl
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 0e85a1b1c02c87388f0fb40847beee40aff2dcbfb4c7e93580d81bfb2f668ec5
  at: '2027-01-01T21:46:52+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The image installs kmctl from the commit of v1.5.0 where the agent's user cannot write, and its build runs kmctl as that user.
  Fails when: applications/hermes-runtime/Dockerfile has no root `uv tool install` of packages/kmctl from github.com/JasperHG90/kmctl at the full commit d0a94d5ba9b266f221f4b7f6575d1a2806c9acde, or that step leaves uv's tool, Python or bin folder at its default or puts one under /opt/data, or uv's .lock is still in the tool folder after the last install, or no build step after the install runs kmctl as uid 10000. The builder writes this test.
- r2: The role fetches the same kmctl commit as the image, to the folder the config task links from.
  Fails when: macos_hermes_sources does not have exactly one entry for https://github.com/JasperHG90/kmctl, or its commit is not d0a94d5ba9b266f221f4b7f6575d1a2806c9acde or differs from the Dockerfile's, or its first two entries are no longer src and whisper.cpp (build steps read them by position), or macos_hermes_dir joined with the entry's name and packages/kmctl/apm is not the folder the rendered config task links. The builder writes this test.
- r3: The config task links kmctl's plugin for Hermes's main profile only, and the main config enables it.
  Fails when: After the rendered config task ran in a temp folder with a stand-in for the plugin's folder, DATA/plugins/kmctl is not a link to that folder, or plugins.enabled in the main config.yaml lacks kmctl or plugins.disabled has it, or triage_profile.yaml or ship_profile.yaml enables kmctl, or the plugins folder of either profile has kmctl. The builder writes this test.
- r4: The config task stops the deploy when the role has not fetched kmctl's plugin.
  Fails when: With the loop plugin's files in place and kmctl's plugin folder missing, the rendered config task exits 0, or its stderr does not name `just macbook`, or it has already written DATA/config.yaml; or it exits nonzero when both are in place. The builder writes this test.
- r5: The MCP server kmctl starts in the sandbox's /opt/data, over the same ssh settings as the server loopctl.
  Fails when: In the rendered config.yaml, mcp_servers.kmctl is missing or not enabled, or its command, its protocol or any argument but the last differs from those of mcp_servers.loopctl, or its last argument does not change to /opt/data and then run `kmctl mcp`. The builder writes this test.
- r6: A call to the server kmctl outlasts its question to the operator, and that question outlasts the chat's own wait.
  Fails when: mcp_servers.kmctl does not set both timeout and elicitation.timeout, or timeout is not greater than elicitation.timeout, or elicitation.timeout is not greater than agent.clarify_timeout. The builder writes this test.
- r7: Of all the toolsets and profiles the config names, only Telegram gets the server kmctl.
  Fails when: platform_toolsets.telegram lacks kmctl, or any other list there has it, or email or a2a no longer names github (a list that names no server gets all of them), or a webhook route's toolsets, triage_profile.yaml or ship_profile.yaml names a kmctl server. The builder writes this test.
- r8: SOUL.md tells Hermes to brief itself with kmctl, and the component page says the plugin's own briefing stays silent here.
  Fails when: No single paragraph of deployments/applications/services/hermes/SOUL.md holds both `kmctl briefing` and .okf/, or no single paragraph of .okf/components/hermes.md holds all of: kmctl, briefing, .okf/ and silent. The builder writes this test.
