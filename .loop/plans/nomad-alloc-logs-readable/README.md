---
type: plan
title: 'Plan: nomad-alloc-logs-readable'
description: Let the operator's localstack session read Nomad alloc logs by adding read-logs to the deploy Nomad policy, the ACL gap behind the 500 Permission denied.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T13:24:06+00:00'
slug: nomad-alloc-logs-readable
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# nomad-alloc-logs-readable

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before running loopctl ticket register.
A hand-written plan's front matter needs type: plan, title, description and
slug; loopctl ticket register fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

`nomad alloc logs` fails because the Nomad token every bare `nomad` command
carries has no `read-logs` capability, not because of a file or podman
permission on the node. Measured read-only on 2026-12-02 with the session's
`nomad/creds/deploy` token (`nomad acl token self` shows `Policies = [deploy]`):
`nomad alloc logs -tail -n 1` failed on 4 of 4 allocs tried, one per node, on
the podman driver: grafana (ubuntu), mlflow (orangepi4a), ov-sync-consumer
(radxa-dragon-q6a) and alloy (firebat). The three on remote clients returned
`500 (Permission denied)`; the one on firebat, the node whose HTTP API the CLI
calls, returned `403 (Permission denied)` for the same token. So the error is
an ACL denial that Nomad reports as 500 when it forwards the stream to another
client. The same token lists those allocs fine, because the policy grants
`read-job`.

Where the token comes from:

- `cli/src/localstack_cli/auth/broker.py:25` brokers `nomad/creds/deploy`, and
  `cli/src/localstack_cli/commands/env.py:37` exports it as `NOMAD_TOKEN`. The
  PATH shims hand bare `nomad` the same token (`.okf/components/localstack-cli.md:79`).
- `deployments/infrastructure/machine_roles.tf:95-108` is the `deploy`
  policy: `submit-job`, `read-job`, `dispatch-job` and `host-volume-*`, and
  the comment at `deployments/infrastructure/machine_roles.tf:71-74` names
  `read-logs` and `read-fs` as left out on purpose.
- The Ansible-owned `developer` policy does grant `read-logs`
  (`bootstrap/roles/nomad_server/files/nomad_developer_policy.hcl:11`), but it
  reaches only Nomad UI logins through `nomad_acl_binding_rule.developer`
  (`deployments/infrastructure/oidc.tf:502-509`). That probably explains why
  the operator could paste consumer logs earlier in the week.
- Docs tell the reader to run `nomad alloc logs` on this session, for example
  `docs/how-to/run-a-backup-job-on-demand.md:44` and
  `docs/how-to/verify-the-workload-identity-chain.md:70`.

The change adds `read-logs` to the `deploy` policy in
`deployments/infrastructure/machine_roles.tf` and updates the comment above it
and the knowledge pages that list what the token can do
(`.okf/components/deployer-credentials.md`, `.okf/components/localstack-cli.md`).
This raises no real ceiling: `submit-job` already lets the token run any job
that prints anything. It leaves out `read-fs`, which `nomad alloc logs` does
not need. The bootstrap Nomad client config (`bootstrap/roles/nomad_client/templates/nomad.hcl.j2`)
and the podman settings (`bootstrap/playbooks/configure_podman.yml`) stay as they
are, because nothing points at them.

Done when, after `just apply` in `deployments/infrastructure`,
`terraform plan` lists only `nomad_acl_policy.deploy` as changed, and a fresh
`localstack login` shell runs `nomad alloc logs -tail -n 1 <alloc>` with exit 0
for the ov-sync-consumer, openviking and bifrost allocs on radxa and for one
alloc on another node.

## Problems

- P1: The `deploy` Nomad policy that `localstack env` and the `nomad` shim hand to the operator has no `read-logs`, so `nomad alloc logs` is denied for every alloc on every node, shown as a 500 on remote clients

## Goals

- G1: The operator reads any alloc's logs with the bare `nomad` CLI from a `localstack login` session

## Outcomes

### O1: The deploy policy grants read-logs and the session can read alloc logs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/machine_roles.tf`
- checked by: `terraform plan` shows only `nomad_acl_policy.deploy` changing; after apply, `nomad alloc logs -tail -n 1` exits 0 for the ov-sync-consumer, openviking and bifrost allocs on radxa and one alloc on another node
- seen by: operator

### O2: The knowledge pages list read-logs among the deploy token's grants
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/deployer-credentials.md`, `.okf/components/localstack-cli.md`
- checked by: `kmctl check` passes and the pages name `read-logs` where they list what `deploy` grants
- seen by: nobody

## Could invalidate this plan

- The operator's report of the same 500 "via my own token" may have come from a token that already holds `read-logs` (a Nomad UI login carrying `developer`). If a token with `read-logs` also gets `500 (Permission denied)` on radxa, there is a second cause on the client side (file mode under `/opt/nomad/data/alloc`, or the podman driver's log files), and granting `read-logs` alone will not fix it. Unknown until a token holding `read-logs` reads an alloc's logs on radxa and on one other node.
