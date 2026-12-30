---
type: plan
title: 'Plan: hermes-on-macbook'
description: "Hermes and hermes-runtime move from radxa to the MacBook, with their data."
slug: hermes-on-macbook
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: [macbook-node]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T12:29:25+00:00'
---

# hermes-on-macbook

Relayed from: none

## Intent

What runs as Hermes on radxa today runs on the MacBook, with its data, and radxa runs neither Hermes nor
`hermes-runtime`. The operator asked for a port on 2026-12-30: the same version, `config.yaml`,
`SOUL.md`, skills, plugins, cron jobs and Vault roles.

**Hermes is native.** Ansible installs Hermes 0.23.4 from source with what the image adds, its dashboard,
Node and whisper.cpp, all pinned. The Nomad job runs in the pool `macbook` with `raw_exec`, and its
data is a real `/opt/data`, so stored paths stay valid. Tasks read `/local`, `/secrets` and `/alloc` today;
`raw_exec` gives them other paths, so the jobspec and `config.yaml` take those from Nomad's variables. The
dashboard becomes a task of its own, because s6 ran it in the image.

Three parts change form (spike:hermes-on-macbook/1). Voice notes go through whisper.cpp with the same
`base` model. The `llm-token-proxy` sidecar becomes the Python proxy `ov-auth-proxy` already is, which
has to pass a streamed answer on as it comes. OpenViking is reached by its edge name, so radxa's
firewall does not open.

**The runtime** is an amd64 image under the `docker` driver (spike:hermes-on-macbook/3), with its keys as
environment variables, its data in a Docker volume and its port on loopback.

**Who finds Hermes** follows: HAProxy to 9119, and agentgateway to A2A on 9900 and the webhook on 8644.
The last two used loopback on radxa and now cross the LAN as plain HTTP, like the dashboard does. Hermes still
checks the token and the signature. pf admits only .30 to 8642 and 9119, and only .50 to 9900 and 8644
(spike:hermes-on-macbook/2). A LaunchDaemon loads the rules at boot.

**The switch.** `hermes_data` is 17 GB, 8.4 GB of it `home/.cache`, and `hermes_runtime_data` 1.1 GB. A
first copy runs while Hermes works on radxa. Then the radxa jobs stop, a second copy takes the rest, and
only then the jobs start on the Mac: two gateways must never read one Telegram bot. The old volumes stay
until the operator says otherwise. Going back is the old jobspecs and those volumes, minus what
happened since. Python environments and Node modules in the data were built for ARM Linux; the ones
the three cron scripts and the skills use are built again.

The `macos_node` role also keeps Spotlight's indexing off, which the operator asked for.

It works when Telegram, email, a cron run, the dashboard, A2A, the maintainer's report and a shell command
work from the MacBook, also after a reboot, and radxa runs neither job.

Not in this ticket: tools for Apple apps, and monitoring of the Mac.

## Problems

- P1: Hermes runs on radxa, where it cannot reach the Apple apps and shares scarce memory.

## Goals

- G1: Hermes and its runtime run on the MacBook with their history and all their present functions.

## Outcomes

### O1: Hermes answers from the MacBook and runs its commands in the MacBook's sandbox
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes-runtime.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/ov_auth_proxy.py`, `deployments/applications/services.tf`, `applications/hermes-runtime/justfile`, `applications/hermes-runtime/start.sh`, `.okf/components/hermes.md`
- checked by: a Telegram message, an email, a cron run, a voice note and a shell command after the switch and after a reboot
- seen by: operator

### O2: Ansible installs native Hermes and its firewall rules on the MacBook
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/playbooks/configure_macbook.yml`, `new:bootstrap/roles/macos_hermes/tasks/main.yml`, `new:bootstrap/roles/macos_hermes/defaults/main.yml`, `bootstrap/roles/macos_node/tasks/main.yml`
- checked by: a second playbook run that changes nothing, and probes of each port from an allowed and another address
- seen by: nobody

### O3: The dashboard, A2A callers and the maintainer's report reach Hermes on the MacBook
- kind: support
- goal: G1
- fixes: P1
- needs: O2
- touches: `deployments/infrastructure/services/haproxy.hcl`, `deployments/applications/services/agentgateway/gateway.yaml`, `docs/reference/edge-routes.md`
- checked by: a dashboard sign-in, an A2A task and a test report
- seen by: calling code

## Could invalidate this plan

- R1: Hermes 0.23.4 or one of its native parts does not run on an Intel Mac. It does, with whisper.cpp in place of faster-whisper (spike:hermes-on-macbook/1).
- R2: The webhook and A2A listeners cannot leave loopback safely, because they rely on it today. pf admits only the named caller (spike:hermes-on-macbook/2).
- R3: The runtime image does not work for amd64 under the Mac's gVisor, or loses its data. It works and keeps it (spike:hermes-on-macbook/3).
