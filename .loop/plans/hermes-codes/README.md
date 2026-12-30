---
type: plan
title: 'Plan: hermes-codes'
description: "Hermes can do real coding work on its MacBook: a large sandbox with build tools, long commands, git push through its GitHub App, and the chat tools that were switched off."
slug: hermes-codes
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-on-macbook]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:21:54+00:00'
---

# hermes-codes

Relayed from: none

## Intent

The operator wants Hermes "to do actual coding", said that its sandbox is far too small, and pointed out
that it has a GitHub App. On 2026-12-30 they asked for the setup on the Mac to be finished without them,
approved further decision records in advance, and asked for pull requests to be landed.

**Size.** The VM `sandbox` gets 12 CPUs, 20 GiB and a 200 GiB disk, and `hermes-runtime` may use 18 GiB.
Both are already live, resized in place with `limactl edit`, and the repository follows here.

**Tools.** The runtime's image gains Go, Rust, CMake, a JDK, SQLite, `just`, ShellCheck, ffmpeg and tmux from Debian,
and LibreOffice with the Python libraries for Word, Excel and PowerPoint files, so that a file Hermes makes
can be opened and turned into a PDF there. The tag becomes 0.1.4.

**Long commands.** A terminal command may take 15 minutes in the foreground. Hermes caps that at 600
seconds unless `TERMINAL_MAX_FOREGROUND_TIMEOUT` says otherwise, and the limit around a tool call has to
be higher than the command's.

**Push.** ADR 0066 forbids a credential in the sandbox, and the App's token can write to every repository
of the operator, private ones too. So a new task of the `hermes` job,
`git-push-proxy`, holds the token, listens on the Mac's loopback, and passes on only pushes to branches under
`hermes/` in the operator's public repositories. git in the sandbox sends pushes there through
`pushInsteadOf`; clones go to GitHub as before. The VM's firewall opens port 1936 next to 1934. The
template only shapes a new VM, so the running one gets the rule by hand: write the new
`sandbox-egress.nft` in the VM and load it with `nft -f`, without restarting the service,
because Docker depends on it. `.okf/nodes/macbook.md` gets that step. The proxy
was tried against GitHub on the Mac before this plan: an allowed branch, a 3 MB push in chunks and a
delete went through, and `main`, a tag, an allowed branch together with `main`, and another owner were refused.
ADR 0080 ships with the ticket, and ADR 0066 and 0078 get a line that names the new port.
`SOUL.md` tells Hermes what the sandbox has and where it may push.

**Chat tools.** `platform_toolsets.telegram` gains `session_search`, `delegation`, `todo`, `vision` and `tts`.
Voice replies use the `say` command of macOS, so no text goes to a cloud voice service. Vision needs a
model that takes images: `gemini/gemini-flash-lite-latest` through agentgateway. `email` and `a2a` stay as they are.
Hermes's fact memory was full at 2,200 characters, so its limit doubles, and that of the user profile too.

`browser` and `a2a` stay disabled, for the reasons `config.yaml` gives.

It works when Hermes, asked for it, builds a Go or Rust program, pushes a `hermes/` branch, is refused on
`main`, and finds something from an older chat.

## Problems

- P1: The sandbox is too small, lacks compilers and stops long commands, so Hermes cannot build real projects.
- P2: Hermes cannot push a commit from the sandbox.
- P3: On Telegram Hermes has no search in older chats, no subagents, no to-do list, no images and no voice.
- P4: Hermes's fact memory is full, so it cannot remember anything new without dropping something.

## Goals

- G1: Hermes does coding work from the first clone to a pushed branch.
- G2: Hermes on Telegram has the tools it ships with, except the ones switched off for safety.

## Outcomes

### O1: The sandbox has the size, the tools and the time for real builds
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `deployments/applications/services/hermes-runtime.hcl`, `applications/hermes-runtime/Dockerfile`, `deployments/applications/services.tf`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `.okf/nodes/macbook.md`
- checked by: tests of the rendered jobs, and a live build in Go and Rust
- seen by: operator

### O2: A push from the sandbox reaches a hermes/ branch of a public repository, and nothing else
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `new:deployments/applications/services/hermes/git_push_proxy.py`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `applications/hermes-runtime/start.sh`, `.okf/components/hermes.md`, `.okf/nodes/macbook.md`, `new:.okf/decisions/0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md`, `.okf/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md`, `.okf/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md`, `deployments/applications/services/hermes/SOUL.md`
- checked by: tests that push with git through the proxy to a local repository, and one live push
- seen by: operator

### O3: Telegram has chat search, subagents, a to-do list, images and voice
- kind: behaviour
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_version.py`, `.okf/components/hermes.md`
- checked by: a test of the toolsets per platform, and one request for each on the live gateway
- seen by: operator

### O4: Hermes's fact memory and user profile hold twice as much
- kind: behaviour
- goal: G2
- fixes: P4
- needs: none
- touches: `deployments/applications/services/hermes/config.yaml`
- checked by: a test of the two limits
- seen by: operator

## Could invalidate this plan

- R1: git cannot push through a plain HTTP address that adds the App's token. It can: spike:hermes-codes/1.
