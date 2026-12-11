---
type: decision
title: "ADR 0053: Jobs read Nomad state through the Task API with their own workload identity"
description: "A job that needs Nomad state asks the Task API with its own workload identity and a job_acl policy, not a runtime socket."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T10:53:08Z
status: stable
sources:
  - resource: "deployments/infrastructure/services/alloy.hcl"
  - resource: "deployments/infrastructure/services/alloy/nomad_alloc_targets.py"
  - resource: "deployments/infrastructure/machine_roles.tf"
related: []
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:24Z
---

# ADR 0053: Jobs read Nomad state through the Task API with their own workload identity

## Context

Alloy needed each log line's Nomad job, because three jobs run a task called
`oauth2-proxy` and their lines could not be told apart. The first design read
container labels through a GET-only proxy in front of the podman socket. It
failed on podman 3.4.4 (jetson-orin-nano, orangepi4a), which reports no network
for host-network containers, so Alloy's `discovery.docker` found none of them
(spike:nomad-log-job-label/8). Nomad knows every allocation and its job, and gives
each task a local API socket it can call with its own identity.

### Who this affects

Anyone who writes a job that needs to know what runs where, under which job.

## Decision

A job that needs Nomad state asks the Nomad Task API socket in its secrets
dir, with its task's workload identity (`identity { env = true }`), and a
`nomad_acl_policy` attached to that one task by `job_acl` grants what it reads.
This keeps the credential inside Nomad: nothing is minted, stored or rotated.
We prefer it over a podman socket proxy, which hides containers on podman
3.4.4 and needs root, and over a token brokered from Vault's Nomad engine,
which adds a Vault role and a renewal path for a read Nomad can answer itself.

- A job that reads Nomad state **MUST** use the Task API socket with its own
  workload identity.
- Its policy **MUST** be attached by `job_acl` to the one task that reads, and
  **MUST** grant only the capabilities its requests need.
- The policy **MUST** live in `deployments/infrastructure/machine_roles.tf`
  with the other Nomad policies, written with `provider = nomad.manage`.
- A job **MUST NOT** mount a container runtime socket to learn what Nomad
  already knows.
- A request **SHOULD** narrow its answer with a filter, such as the node, and
  ask for no more than it uses, such as `task_states=false`.

## Consequences

### What becomes easier

- The answer is the same on every podman version, because it comes from
  Nomad, not the container runtime.
- No new job, no root container, and no secret to rotate.

### What becomes harder

- The reader is a task inside the job that needs the data, so its resources
  come out of that job's share on full nodes.
- `read-job` is namespace-wide: the task can read every job's spec in
  `default`, not only allocation lists. Nomad has no narrower capability for
  `GET /v1/allocations`.

### Risks we accept

- A task's image that fails to pull fails the whole allocation, whatever its
  restart policy says (spike:nomad-log-job-label/16). For a system job that
  means a node stops running it until the next change. We pull the image on
  every node before an apply that adds one.

## Revisit when

- Nomad adds a capability narrower than `read-job` for listing allocations.
- Alloy, or another reader, gains native Nomad service discovery for log
  targets.
- A second job needs the same data, which argues for one shared writer.
