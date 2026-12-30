---
type: eval
title: 'Eval: hermes-update-1-1'
description: 'Definition of done for hermes-update-1-1: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T23:19:24+00:00'
slug: hermes-update-1-1
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: e75f242ccb26b14437079192d56f6fc62910f38939b5a5e69c65527733442c66
  at: '2026-12-30T23:19:24+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The role builds Hermes v1.1.2 and the Nomad job runs that same build.
  Fails when: The new test fails: `macos_hermes_version` in the role macos_hermes or `hermes_version` in deployments/applications/services.tf is not 1.1.2; or the commit of the source `src` in `macos_hermes_sources` is not d8778557d325ba4ad5c7da02ec9717c7e7b72e66, the commit of tag v1.1.2.
- r2: The role installs the Node and PyAV versions that v1.1.2 locks.
  Fails when: The new test fails: `macos_hermes_node_version` is not 26.15.1; `macos_hermes_node_sha256` is not e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32, the checksum of the darwin-x64.tar.gz archive the role downloads (pm/lock.json has the one of the .tar.xz, which would not match); or `macos_hermes_av_version` is not 18.1.1.
- r3: When v1.1.2 closes the shared ssh connection of an idle chat, the wrapper asks ssh to stop it and lets the running commands of other chats finish.
  Fails when: The new test fails. It runs files/ssh with a stand-in for /usr/bin/ssh that prints its arguments. For `-o`, `ControlPath=/tmp/a b.sock`, `-O`, `exit`, `--`, `agent@host` the stand-in does not get exactly `-o`, `ControlPath=/tmp/a b.sock`, `-O`, `stop`, `--`, `agent@host`; or an ordinary command, `-o`, `ControlPath=/tmp/a b.sock`, `-p`, `2222`, `--`, `agent@host`, `echo -O exit`, is not passed on unchanged.
- r4: The new defaults of v1.1.2 that act unasked or spend model requests are set to what 0.23.4 did.
  Fails when: The new test fails: in the rendered config.yaml, one of these is missing or has another value: `cron.proactive` false, `display.prompt_suggestions` false, `plugins.auto_apply` false, `plugins.auto_update_check_hours` 0, `compression.prepare_ahead` false, `delegation.max_iterations` 250, `goals.max_turns` 20 (each false is the boolean); or `plugins.disabled` does not hold hermes-mobile-app-connector.
- r5: The dashboard task keeps its sessions in its own process, as it did in 0.23.4.
  Fails when: The new test fails: in the rendered config.yaml, `dashboard.sessions` is not `legacy`, or the `dashboard` section lost `public_url` or `trusted_proxies`.
- r6: Hermes 1.1.2 runs with the limits and choices that 0.23.4 had.
  Fails when: The new test fails: `hermes_version` in services.tf is not 1.1.2; or, in the rendered config.yaml, `plugins.enabled` is not exactly ask_diagnostician, ask_maintainer and mac_tools_guard, `agent.disabled_toolsets` lacks browser or a2a, `sessions.auto_prune` is not false, `memory.provider` is not openviking_tools, `terminal.backend` is not ssh, or `mac` is in the `platform_toolsets` list of a platform other than telegram or missing from telegram's.
- r7: The way back from 1.1.2 to 0.23.4 is written down, including the copy of the data and the shared MacTools app.
  Fails when: The new test fails: .okf/components/hermes.md has no section whose heading has both `back` and `0.23.4`; or that section does not have, in this order, `nomad job stop hermes`, a step that puts `/opt/nomad/hermes/data-0.23.4` back at `/opt/data`, and a step that applies the applications root with `hermes_version` at 0.23.4 again; or it does not say that 1.1.2 changed `state.db`, which is why the copy is needed; or it does not say that MacTools, one app that all versions share, has to be built again by running the role (`just macbook`) with the old version.
- r8 (judgment): On the live MacBook Hermes 1.1.2 answers with its tools, limits, connections and data, and the way back is there.
  Fails when: The builder's record of the live run, made after the switch, lacks or shows failing any of: the running gateway and dashboard processes start from /opt/nomad/hermes/1.1.2, whose source is at commit d8778557d325ba4ad5c7da02ec9717c7e7b72e66 (/health may give its version as `unknown`); /health answers ok; one request to the gateway's API each that gets an answer from the shell in the sandbox and from an OpenViking tool; a request for a `mac` tool over that API that ends in the guard's refusal, with the `mac` server connected; the plugins that are loaded, compared with those of 0.23.4, with none more, and a tool list without a `mobile_*` tool; /opt/data/config.yaml, read after the start, still has `delegation.max_iterations` 250, which a config migration of 1.1.2 can delete; the log shows Telegram and mail connected; the webhook route answers; A2A answers through the tunnel; the dashboard answers at its edge name; the cron scheduler runs, with as many jobs as before and one job that ran after the switch; /opt/nomad/hermes/0.23.4 is still there; and /opt/nomad/hermes/data-0.23.4 has a state.db at schema 33, which shows the copy was made before 1.1.2 opened the data. The record holds counts and states, and no content of the operator's. A Telegram chat or a dashboard sign-in that only the operator can do does not fail this row.
- r9: The cluster maintainer watches the version of Hermes that runs on the Mac.
  Fails when: The new test fails: the `hermes` entry of applications/cluster-maintainer/internal/components/components.yaml does not have exactly one pin, with the file bootstrap/roles/macos_hermes/defaults/main.yml; or the pin's pattern does not match exactly once in that file, or its group does not give 1.1.2.
- r10: The image for going back to radxa stays at 0.23.4 while the Mac moves on.
  Fails when: The new test fails: the one FROM line of applications/hermes/Dockerfile is not nousresearch/hermes-agent:v0.23.4, or `macos_hermes_version` in the role is not 1.1.2; or the existing test that the role installs the same plugins as the image, which the command also runs, still fails when the two versions differ.
