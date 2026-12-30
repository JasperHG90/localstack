---
type: decision
title: "ADR 0079: Hermes's loopback listeners reach agentgateway through a restricted ssh tunnel"
description: "Hermes's A2A and webhook ports stay on loopback at both ends of an ssh tunnel, whose key opens those two listeners only."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T16:24:32Z
status: stable
sources:
  - resource: "bootstrap/roles/hermes_tunnel"
  - resource: "bootstrap/roles/macos_hermes"
  - resource: "deployments/applications/services/hermes.hcl"
related:
  - /decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md
  - /decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md
verified:
  - by: human:JasperHG90
    at: 2026-12-30T17:49:28Z
---

# ADR 0079: Hermes's loopback listeners reach agentgateway through a restricted ssh tunnel

## Context

Hermes moved to the MacBook, and agentgateway stayed on radxa. agentgateway sends Hermes two
things over loopback: tasks from other agents (A2A, port 9900) and the cluster maintainer's
reports (a webhook, port 8644). A report enters the operator's chat with the operator's
authority. So [ADR 0075](/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md)
keeps that port on loopback. On two machines, loopback alone no longer joins them.

### Who this affects

The operator, and anyone who changes Hermes, agentgateway or radxa's sshd.

## Decision

A Nomad task on the MacBook keeps an ssh tunnel open to radxa. It listens on radxa's loopback
9900 and 8644, and leads to the same two ports on the Mac's loopback. Neither port is on the
network, the traffic is encrypted, and agentgateway's configuration stays the same.

We rejected opening the ports on the Mac to radxa's address: the traffic would cross Wi-Fi in
the clear, with the tokens in it, and any program on radxa could still send it. We rejected
moving agentgateway to the Mac, because it has no build for an Intel Mac and every other job
depends on it.

- Both listeners **MUST** stay on loopback at both ends.
- The tunnel's key **MUST** be able to open those two listeners and nothing else: no shell, no
  other listener, no way out to another host.
- The key **MUST** be made on the Mac and **MUST NOT** be copied into Vault or Terraform state.
- The tunnel **MUST** check radxa's pinned host key.
- The tunnel **MUST** be a Nomad group of its own, so that Hermes runs on without it.
- Both ends **MUST** drop a dead connection within five minutes.

## Consequences

### What becomes easier

- Hermes can move to another machine without a change to agentgateway or the firewall.
- One task's state shows whether other agents can reach Hermes.

### What becomes harder

- A2A and reports have one more part that can fail. Telegram, email and the dashboard do not
  use the tunnel.
- `just macbook` now also changes radxa: a user and a block in `sshd_config`.

### Risks we accept

- Any program on radxa or the Mac can dial the two ports, as before on radxa. A2A checks a
  token, and the webhook checks a signature.
- After a cut, radxa holds the ports for up to 45 seconds. Calls in that time fail.
- Nothing watches the Mac yet, so nobody is told when the tunnel is down.

## Revisit when

- agentgateway gets a build for the machine Hermes runs on.
- A third port needs the same way in, or both machines join one private network.

## Corrections

- 2026-12-30: the alert `HermesDown` now reports a tunnel that has not run for five minutes,
  also when the Mac is off. A tunnel that keeps failing and starting again may not set it off.
