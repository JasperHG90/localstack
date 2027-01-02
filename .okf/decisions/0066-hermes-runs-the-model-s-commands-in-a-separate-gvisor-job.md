---
type: decision
title: "ADR 0066: Hermes runs the model's commands in a separate gVisor job"
description: "Hermes keeps its tokens in one Nomad job and runs the model's shell, files, Python and browser in another, under gVisor."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-17T07:23:30Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes-runtime.hcl"
  - resource: "bootstrap/roles/gvisor_runtime"
  - resource: "applications/hermes-runtime"
related:
  - /prototypes/hermes-shell-in-a-gvisor-sandbox-over-ssh/README.md
  - /decisions/0064-cluster-agents-get-github-credentials-as-github-app-tokens-minted-by-vault.md
verified:
  - by: human:JasperHG90
    at: 2026-12-17T11:36:05Z
---

# ADR 0066: Hermes runs the model's commands in a separate gVisor job

## Context

Hermes runs commands a model writes, with approvals off. Until now they ran in
the same container as Hermes. They could read its Telegram, email, Nomad and
GitHub tokens and reach every service on the LAN. A web page with hidden
instructions could use all of it. Commands and the browser also took memory
from the gateway. Sandbox products such as agent-sandbox need Kubernetes, and
this cluster runs Nomad.

### Who this affects

The operator, who runs the cluster and talks to Hermes. Anyone who writes a
Hermes skill or cron job that uses the shell.

## Decision

The model's shell, file tools, Python and browser run in their own Nomad job,
`hermes-runtime`, under gVisor. Hermes reaches it over SSH.

A bug in a command now costs the sandbox and not the tokens, and each side has
its own memory limit.

A plain second container shares the host kernel with code we do not trust.
Firecracker needs `/dev/kvm`, which radxa lacks. Turning approvals on stops
every cron job.

- The runtime **MUST NOT** hold a credential, and Hermes **MUST NOT** pass one.
- The runtime **MUST NOT** mount `hermes_data`.
- The runtime **MUST** reach only the internet and Hermes's OpenViking proxy.
- Hermes **MUST NOT** offer `browser_exec`, which runs the model's Python beside
  the tokens.
- A Hermes tool that takes a file path **MUST** read it from the runtime.
- The runtime's Podman service **MUST NOT** start without the egress rules.

## Consequences

### What becomes easier

- The runtime can use up to 3 GB and all eight cores without slowing the
  gateway.
- A runtime that crashes restarts by itself while Hermes keeps running.
- Rebuilding the tools the model uses does not touch Hermes.

### What becomes harder

- `git push` has no login in the shell. GitHub writes go through the `github`
  tools.
- A skill can no longer ask Nomad, Consul or another lab service from the shell.
- Only `/opt/data` in the runtime survives a restart, and it is a separate
  volume from Hermes's own.
- The node needs gVisor, a second Podman socket and its own firewall table.

### Risks we accept

- The model can still read and write OpenViking as Hermes, as its tools already
  let it.
- The model can send anything in the runtime's files to the internet.
- Memory oversubscription is now on for the whole cluster. Radxa can run short
  when the runtime bursts while other jobs are at their limits.

## Revisit when

- Nomad's Podman driver can pick a runtime per task, which removes the second
  socket.
- Hermes ships a sandbox backend that needs no SSH.
- Radxa runs out of memory because of a burst.

## Corrections

- 2026-12-30: the runtime also reaches Hermes's git push proxy, port 1936 on the Mac
  ([ADR 0080](/decisions/0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md)).
- 2027-01-01: approvals are on in chats. A decision model judges the commands that Hermes marks as
  risky ([ADR 0092](/decisions/0092-a-decision-model-judges-hermes-s-risky-commands.md)). This
  sandbox stays the barrier.
- 2027-01-02: the runtime also reaches forage, port 3672 on the Mac
  ([ADR 0095](/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md)).
