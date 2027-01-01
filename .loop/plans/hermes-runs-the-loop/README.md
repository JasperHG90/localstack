---
type: plan
title: 'Plan: hermes-runs-the-loop'
description: "Hermes on the MacBook works loop tickets in its sandbox, with loopctl's gates run there over ssh and approvals asked in Telegram."
slug: hermes-runs-the-loop
schema_version: '2.0'
status: draft
epic: hermes-macbook
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2027-01-01T11:09:50+00:00'
---

# hermes-runs-the-loop

Relayed from: none

## Intent

loopctl 4.3.0 supports a Hermes whose commands run in a sandbox over ssh, which is how ours runs (ADR 0066).
Hermes, its tokens and the Telegram bot stay on the Mac. The repository and loopctl are in the sandbox. The
plugin runs each gate there, and Hermes starts `loopctl mcp` there over an ssh connection of its own.

It works when Hermes lands one small ticket as a pull request from `hermes/land/TICKET`, after the operator
approved one step in Telegram.

What has to change:

- The sandbox image gets loopctl 4.3.0 or later, installed as root where the agent cannot write, and
  the root-owned machine file (/etc/loopctl/machine.toml) with `agent = "hermes"` and `land_prefix = "hermes/land/"`. The push proxy accepts
  `hermes/` branches already.
- Nomad writes Hermes's `config.yaml`, so what `loopctl plugin install` changes there would be lost. The plugin's
  files, `plugins.enabled` and the `loopctl` MCP server are declared in this repository, as the harness's page
  "Run Hermes in a sandbox over ssh" lists them.

- A skill for Hermes, asked for by the operator on 2027-01-01, holds the procedure for any repository:
  1. Clone the repository in the sandbox, or update the clone that is there.
  2. When the remote has the branch `loop-state`, run `loopctl state pull` and work through the loop.
  3. When it has none and `.loop/config.toml` is missing, ask the operator whether to set the loop up. On yes, follow
     `loop-harness:init-loop` with `land = "pr"`. On no, or with no answer, work without the loop.
  4. When it has a config and no such branch, ask the operator before starting an empty state.
  5. Never set up the loop, or replace a clone's state, without that yes.

Tried on 2027-01-01 with loopctl 4.3.0: `loopctl state pull` in a fresh clone of this repository wrote 4548 files and
`loopctl status` read them. In a repository without the loop, the commit gate and the state guard let `ls` through.

The gates in the sandbox are guardrails: a model that means to can edit `.loop/` or run a changed loopctl. The
boundary is the push proxy and the operator's merge of the pull request.

The work on the GitHub label `Hermes` needs this too.

## Problems

- P1: Hermes cannot run the loop, because its sandbox has no loopctl and its config has no loopctl plugin or server.

## Goals

- G1: Hermes works loop tickets from its sandbox under the same gates as Claude Code, and the operator approves in Telegram.

## Outcomes

### O1: Hermes lands a ticket as a pull request after an approval in Telegram
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/hermes-runtime/Dockerfile`, `new:deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`
- checked by: `loopctl doctor` in the sandbox, a refused commit, and one ticket landed from Telegram
- seen by: operator

## Could invalidate this plan

- R1: The harness tested this with a real ssh server on Linux, not in gVisor, on macOS or in a live Telegram chat.
- R2: `loopctl mcp` works in the one folder it was started in, and its tools take no repository. Hermes can clone many
  repositories, but its loop tools reach only one. This needs a change in the harness, or one server per repository.
- R3: State cannot come back. `loopctl state push` pushes the branch `loop-state`, and the push proxy accepts only
  `hermes/`. Two clones that both move tickets also diverge. Allowing that branch changes ADR 0080.
- R4: The remote state can be old. On 2027-01-01 this repository's was from 2026-12-28, 1027 state commits behind, so
  Hermes would see finished tickets as open.
- R5: The plugin refuses a command when its gate cannot answer from the sandbox, so a fault there could stop all of
  Hermes's shell work, outside the loop too.
