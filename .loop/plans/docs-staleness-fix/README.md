---
type: plan
title: 'Plan: docs-staleness-fix'
description: Fix the 69 outdated or wrong claims a docs staleness scan found in docs/, .okf/ and the READMEs.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T18:44:52+00:00'
slug: docs-staleness-fix
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# docs-staleness-fix

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

Fix every claim a docs staleness scan (2026-12-13) found outdated or wrong:
69 findings across `docs/`, `.okf/` concepts (components, nodes,
architecture, practices, proposals, manifesto, index) and the READMEs it
named, plus the stale comment at `deployments/applications/services.tf`
that says OpenObserve's oauth2-proxy runs on orangepi4a. Each finding is
rechecked against the current code before its edit. One that turns out
false is skipped and named in the report with the reason.

No code, jobspec or Terraform resource changes. The one Terraform edit is a
`#` comment inside a `locals` block, outside any heredoc or `templatefile`
body, so it changes no plan. `.okf/decisions/` records are not touched,
and generated indexes (`docs/*/README.md`, `.okf/*/index.md`) change only
through `kmctl check` with fix.

The outcome that shows it worked: every row of the signed eval passes. The
rows are greps that fail if a fixed claim comes back (otel-postgres on
jetson-orin-nano, `alert-rules.yaml`, shebang-less applications recipes,
three oauth2-proxy tasks, eight buckets, draft status on built proposals),
plus `kmctl check`, `just pre_commit` and `uv run --directory cli pytest`.

## Problems

- P1: Pages still name parts that were removed or moved: the OpenObserve oauth2-proxy (a third `oauth2-proxy` task, a Vault login in front of OpenObserve), the shebang-less applications recipes, `rebuild_*` recipes in `deployments/applications/justfile`, the Jetson hermes firewall rule, `alert-rules.yaml`, `ov_retrieval`, an unused bootstrap variable, and the infrastructure-root `ScrapeJobMissing` alert.
- P2: Lists leave out parts that exist now: otel-hostmetrics, otel-postgres, openobserve-watcher, Dex, OpenFGA, the `fulladmin` group, the bifrost-agent action, the fifth `nomad.manage` resource, the third token patch, the kmctl-check and drawio-export hooks, and other sign-in surfaces that skip MFA.
- P3: Built or fixed things are written as future, draft or still broken: the postgres-dynamic-credentials and vault-login-mfa proposals, `openobserve-ci-ingest`, per-lease Postgres users in the manifesto, and reference pages that components say are still wrong but were fixed.
- P4: Numbers, placements and line references drifted: otel-postgres placement, CPU and memory reservations, bucket and firewall counts, section counts in `.okf/index.md`, and `file:line` references in `.okf/architecture/deployment-layers.md`.
- P5: Two links point at paths that do not exist.

## Goals

- G1: A reader of `docs/`, `.okf/` or a README gets claims that match the code as it is today.

## Outcomes

### O1: Removed or moved parts are no longer described as present
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `docs/how-to/respond-to-a-retrieval-quality-alert.md`, `docs/reference/monitoring.md`, `.okf/components/devcontainer.md`, `.okf/components/deployer-credentials.md`, `.okf/components/hermes.md`, `.okf/components/driftwatch.md`, `.okf/components/terraform-roots.md`, `.okf/components/observability-pipeline.md`, `.okf/components/openviking-service.md`, `.okf/nodes/placement.md`, `.okf/nodes/radxa-dragon-q6a.md`, `.okf/architecture/deployment-layers.md`, `applications/openviking/README.md`, `applications/driftwatch/README.md`, `bootstrap/README.md`, `deployments/applications/services.tf`
- checked by: eval rows grepping for the removed claims
- seen by: operator

### O2: Lists name the parts that exist today
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `README.md`, `docs/README.md`, `docs/how-to/expose-python-metrics-to-prometheus.md`, `docs/reference/vault-login-mfa.md`, `docs/reference/cluster-roles.md`, `docs/reference/vault-human-auth.md`, `.okf/components/host-firewall.md`, `.okf/components/vault-identity.md`, `.okf/components/localstack-cli.md`, `.okf/components/container-registry.md`, `.okf/nodes/firebat.md`, `.okf/nodes/ubuntu.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/jetson-orin-nano.md`
- checked by: eval rows grepping for the added names
- seen by: operator

### O3: Built things read as built
- kind: behaviour
- goal: G1
- fixes: P3
- needs: none
- touches: `.okf/proposals/postgres-dynamic-credentials.md`, `.okf/proposals/vault-login-mfa.md`, `.okf/manifesto.md`, `.okf/components/mlflow.md`, `.okf/components/openobserve.md`, `.okf/components/dash.md`, `.okf/components/registry-ui.md`, `.okf/components/nats.md`
- checked by: eval rows on the proposals' status and the removed "until" wording
- seen by: operator

### O4: Numbers, placements and line references match the code
- kind: behaviour
- goal: G1
- fixes: P4
- needs: none
- touches: `.okf/components/seaweedfs.md`, `.okf/components/index.md`, `.okf/index.md`, `docs/how-to/narrow-the-monitoring-firewall-rules.md`, `docs/explanation/retrieval-quality-canary.md`, `.okf/architecture/cluster-c4/edge.drawio`, `.okf/architecture/cluster-c4/edge.drawio.png`
- checked by: eval rows on otel-postgres placement and the bucket count, and `kmctl check`
- seen by: operator

### O5: Every link resolves
- kind: behaviour
- goal: G1
- fixes: P5
- needs: none
- touches: `.okf/components/tailscale-subnet-router.md`
- checked by: an eval row grepping for the dead plan path
- seen by: operator

## Could invalidate this plan

- none
