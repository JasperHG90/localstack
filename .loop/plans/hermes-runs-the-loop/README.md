---
type: plan
title: 'Plan: hermes-runs-the-loop'
description: "Hermes on the MacBook works loop tickets in its sandbox, with loopctl's gates run there over ssh and approvals asked in Telegram."
slug: hermes-runs-the-loop
schema_version: '2.0'
epic: hermes-macbook
depends_on: [push-proxy-branch-list]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2027-01-01T11:09:50+00:00'
---

# hermes-runs-the-loop

Relayed from: none

## Intent

Hermes works loop tickets in any repository it clones, under the gates Claude Code has, and the operator approves
steps in Telegram. loopctl 4.4.1 supports a Hermes whose commands run in a sandbox over ssh, which is how ours runs
(ADR 0066). Hermes, its tokens and the Telegram bot stay on the Mac. The repository and loopctl are in the sandbox.
The plugin runs each gate there, and Hermes starts `loopctl mcp` there over an ssh connection of its own.

It works when Hermes lands one small ticket as a pull request from `hermes/land/TICKET`, after the operator approved
one step in Telegram.

What changes:

- The image `hermes-runtime` gets loopctl 4.4.1, installed as root where the agent cannot write, and the root-owned
  machine file (/etc/loopctl/machine.toml) with `agent = "hermes"` and `land_prefix = "hermes/land/"`. The image build
  runs loopctl as the agent's user, so a broken install fails there. The harness's repository is private and stays so
  (the operator, 2027-01-01). `just rebuild` therefore makes the wheel on the operator's machine from the pinned
  commit, and the image, which is private too, is built from that. The wheel is never committed.
- Nomad writes Hermes's `config.yaml`, so what `loopctl plugin install` changes there would be lost. This repository
  declares the plugin and the `loopctl` MCP server instead. The role `macos_hermes`, which installs Hermes on the Mac,
  copies the plugin's folders `hermes`, `skills` and `agents` of the same release there, side by side, from the
  operator's machine. The playbook runs before the apply. The job's `config` task links them
  into Hermes's plugins folder and stops the deploy when they are missing, because Hermes ignores a plugin it cannot
  find and would run without gates.
- One test holds the version in the image, in the role and in the devcontainer together.
- The server `loopctl` goes in the toolsets of Telegram only. Mail, other agents and the profiles for triage and for
  building an issue do not get it: nobody can answer a question there. Scheduled jobs have no toolset list, so they
  get it too, and each question in one counts as no.
- The server gets `timeout: 7200` and `elicitation.timeout: 7000`. An open question holds up every other call to the
  server, so `agent.clarify_timeout` stays far under an hour (spike:hermes-runs-the-loop/4).
- `start.sh`, `browse` and `sshd_config` in the image become writable by root only. The agent's user can change them
  today, and root runs `start.sh`.
- A skill for Hermes, asked for by the operator on 2027-01-01, holds the procedure for any repository:
  1. Clone the repository in the sandbox, or update the clone that is there.
  2. When the remote has the branch `loop-state`, run `loopctl state pull` and work through the loop.
  3. When it has none and `.loop/config.toml` is missing, ask the operator whether to set the loop up. On yes, follow
     `loop-harness:init-loop` with `land = "pr"`. On no, or with no answer, work without the loop.
  4. When it has a config and no such branch, ask the operator before starting an empty state. On no, or with no
     answer, change nothing there and say why: loopctl refuses every commit in a clone with `.loop/` and no green stamp.
  5. Never set up the loop, or replace a clone's state, without that yes.
  6. When a gate cannot run because the sandbox lacks a tool, name the tool and stop. Do not try to get round the gate.
  7. Push the state after a ticket lands. When loopctl says that two clones diverged, stop and ask the operator.

`terminal.cwd` stays `/opt/data`, the folder that holds the clones: the loop tools work in the repository the chat's
terminal is in, and each takes a `repository`. A grant counts in one repository only.

The gates in the sandbox are guardrails: a model that means to can edit `.loop/` or run a changed loopctl. The
boundary is the push proxy and the operator's merge of the pull request.

What Hermes loses: in a clone that has `.loop/`, each commit needs a green stamp, also for work that is no ticket and
also from mail, other agents and scheduled jobs. This is what "the same gates as Claude Code" means. This repository
has `.loop/`, and its gates need Terraform, Nomad and more, which the sandbox lacks. So after the deploy Hermes can read
and try things in a clone of this repository from a chat, and cannot commit there. Building a GitHub issue of this
repository still works, because the profile `ship` does not get the plugin. Commits in repositories without `.loop/`
stay as they are. The component page and SOUL.md say this.

Left out: the tools for this repository's gates in the sandbox. The first ticket is in a repository whose gates run there.

The plugin also refuses typed input to a background process, everywhere. The component page says so too.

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
- touches: `applications/hermes-runtime/Dockerfile`, `new:deployments/applications/services/hermes/skills/devops/run-the-loop/SKILL.md`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services.tf`, `bootstrap/roles/macos_hermes/tasks/main.yml`, `bootstrap/roles/macos_hermes/defaults/main.yml`, `applications/hermes-runtime/justfile`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`
- checked by: tests on the rendered job, config and image, then a refused commit and one ticket landed from Telegram
- seen by: operator

## Could invalidate this plan

- R1: The plugin runs five loopctl checks in the sandbox before each shell command, and refuses the command when they
  do not answer in 25 seconds. If they are slow or fail under gVisor, all of Hermes's shell work slows down or stops.
  Settled: under gVisor they took 1.2 s, and at most 2.7 s with four calls at once (spike:hermes-runs-the-loop/2).
- R2: Hermes runs with approvals off (`approvals.mode` and HERMES_YOLO_MODE). If Hermes then answers loopctl's
  questions itself, the model approves its own steps and the operator is never asked. Settled: Hermes 1.1.2 asks in
  Telegram with those settings, and a webhook run or a scheduled job gets a no at once (spike:hermes-runs-the-loop/3).
- R3: Two clones that both move tickets diverge. If `loopctl state push` or `loopctl state pull` then overwrites one
  side without saying so, Hermes can destroy the operator's loop records. Settled: both refuse and move nothing. Only
  `state pull --replace` drops a side, and it keeps a backup ref, so the skill asks the operator first
  (spike:hermes-runs-the-loop/1).
