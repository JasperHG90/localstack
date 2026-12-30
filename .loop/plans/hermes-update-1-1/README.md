---
type: plan
title: 'Plan: hermes-update-1-1'
description: "Hermes on the MacBook moves from hermes-agent 0.23.4 to 1.1.2."
slug: hermes-update-1-1
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-apple-tools]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T23:02:55+00:00'
---

# hermes-update-1-1

Relayed from: none

## Intent

The operator asked on 2026-12-30 to move Hermes on the MacBook to hermes-agent v1.1.2. Version 1.1.0 added
`approvals.tools`, which can ask the operator in chat before one tool runs. The next tools, Shortcuts first,
need it. Later versions also fix published security flaws.

The role `macos_hermes` builds each version in a folder of its own, so 0.23.4 stays on the Mac to go back to.
Hermes's data in `/opt/data` is copied before the new version opens it, because it may change the databases.

Behaviour stays as it is: the same tools per platform, plugins, memory provider, voice, web interfaces and
sandbox. New defaults that spend model requests or change things unasked are turned off: suggested scheduled
jobs, suggested prompts, and plugins that update or install themselves.

Three things must change with it (spike:hermes-update-1-1/1):

- The wrapper `bootstrap/roles/macos_hermes/files/ssh`, because v1.1.2 closes its shared connection as
  `-O exit -- TARGET`.
- `dashboard.sessions: legacy`, so the separate dashboard task works as it did.
- Node's pin, to the version v1.1.2 names in its lock file.

The switch: stop the job, clone `/opt/data`, apply, check. The clone takes no space at first, and stays
until the operator says it may go.

It works when Hermes 1.1.2 answers on the Mac with the tools it had, its guard still refuses `mac` outside
Telegram, and the way back is written down.

## Problems

- P1: Hermes 0.23.4 cannot ask the operator before one tool runs, and has published flaws fixed later.

## Goals

- G1: Hermes runs v1.1.2 on the MacBook and behaves as before.

## Outcomes

### O1: Hermes on the MacBook runs v1.1.2 with the same tools, plugins and data
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/roles/macos_hermes/defaults/main.yml`, `bootstrap/roles/macos_hermes/files/ssh`, `deployments/applications/services.tf`, `deployments/applications/services/hermes/config.yaml`, `.okf/components/hermes.md`
- checked by: drift tests of the pins and settings, and a live record on the Mac
- seen by: operator

## Could invalidate this plan

- R1: v1.1.2 or one of its packages may not build on an Intel Mac. Settled, it builds: spike:hermes-update-1-1/1.
- R2: Our plugins, the OpenViking memory provider or the config may not load in v1.1.2. Settled,
  they work: spike:hermes-update-1-1/1.
- R3: v1.1.2 may change the databases in `/opt/data` so that 0.23.4 cannot open them, which makes the copy the
  only way back. It does change them, and the switch makes the copy first: spike:hermes-update-1-1/1.
