---
type: plan
title: 'Plan: hermes-apple-tools'
description: "Hermes reads the operator's apps on its MacBook, from Calendar to WhatsApp, writes only events, reminders and mail drafts, and controls Spotify."
slug: hermes-apple-tools
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: [hermes-codes]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T12:29:27+00:00'
---

# hermes-apple-tools

Relayed from: none

## Intent

Hermes gets tools for the operator's apps on its MacBook. The operator chose on 2026-12-30: read all, write
some. "Write some" is creating and editing events and reminders, and drafting mail. Nothing is sent or
deleted. They asked for Calendar, Reminders, Mail, Notes and Messages first, and then for Contacts, Finder,
WhatsApp and Spotify among others. They turned down a paid product, so this is a program of our own.

**One app, one server.** `MacTools.app` is a small Swift program that talks to Calendar, Reminders and
Contacts. It also starts `server.py`, the MCP server Hermes uses, which reads the databases of Mail, Notes,
Messages and WhatsApp, reads files in Desktop, Documents and Downloads, drafts mail and controls Spotify through
AppleScript. Hermes starts it as an MCP server named `mac`.

**Why an app.** macOS gives permissions to an app, and it refuses a program it counts as part of Nomad
(spike:macbook-node/1). `MacTools.app` starts itself again as its own responsible process, and what it starts counts
as the app. So only this app gets Full Disk Access, and Nomad and Hermes do not. `MacTools serve` takes no
arguments: it starts the interpreter and the `server.py` it was built with, so nobody can hand it another
program. Ansible builds the app on the Mac and signs it with a certificate it makes there once, so that an
update keeps the permissions.

**The limits are in code.** No tool sends or deletes. An event with guests cannot be changed, because the
calendar server would mail them. Spotify can be played, paused and skipped, which touches nobody's data.

A plugin, `mac_tools_guard`, refuses every tool of the `mac` server unless the call comes from a Telegram chat. It uses
Hermes's `pre_tool_call` hook, which also refuses when the hook fails. Lists in `platform_toolsets` are not
enough: any session with the `cronjob` tool can make a job, and a job's own list can name the server or get it
by naming none. So email, A2A, cron, the dashboard and Hermes's API are all refused. `email` and `a2a` also name
`github` as their only server, so they do not see the tools.

**What stays open.** Mail and messages can carry instructions for the model, and Hermes runs without
approvals. On Telegram it still has the web and the shell, so such text could make it leak what it reads. A
native program that runs as the Mac's user can change the Python environment or read the signing key, and so
borrow the permissions. The model's own code cannot: it runs in the sandbox. The operator asked for reading;
ADR 0081 states these risks.

**What a person has to do.** macOS asks once per permission, on the Mac's screen. Opening `MacTools` asks for
all of them and opens the page for Full Disk Access. Until then every tool answers with what is missing.
WhatsApp also has to be linked to a phone first. A how-to page covers it.

It works when, after those clicks, Hermes on Telegram reads tomorrow's events, adds a reminder that shows on
the operator's phone, summarizes a mail and leaves a draft. Before the clicks, it works when Telegram has
the tools, each says which permission is missing, and a call from anywhere else is refused.

## Problems

- P1: Hermes cannot see or use the operator's apps on the Mac it runs on.

## Goals

- G1: Hermes works with the operator's apps within the limits the operator set.

## Outcomes

### O1: Hermes on Telegram, and only there, reads the operator's apps, writes only events, reminders and mail drafts, and controls Spotify
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `new:applications/mac-tools/server.py`, `new:applications/mac-tools/main.swift`, `new:deployments/applications/services/hermes/mac_tools_guard.py`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `new:docs/how-to/let-hermes-use-your-mac-apps.md`, `new:.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`
- checked by: tests of the readers on databases made for them, a test of the list of tools, a test of the guard, and live calls from the gateway
- seen by: operator

### O2: The playbook builds, signs and installs MacTools.app, and an update keeps its permissions
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/roles/macos_hermes/tasks/main.yml`, `bootstrap/roles/macos_hermes/defaults/main.yml`, `new:applications/mac-tools/build.sh`, `new:applications/mac-tools/Info.plist`
- checked by: a test of the role, and two builds on the Mac with the same identity
- seen by: operator

## Could invalidate this plan

- R1: The app cannot be signed so that macOS keeps its permissions after an update. It can: spike:hermes-apple-tools/1.
- R2: Giving Full Disk Access to the app gives it to Nomad or Hermes too, or does not reach the server the app starts. macOS counts the app as responsible for itself and for what it starts: spike:hermes-apple-tools/1.
- R3: The databases of Mail, Notes and Messages cannot be read by a program of ours. They can: spike:hermes-apple-tools/2.
