---
type: decision
title: "ADR 0045: Run OpenObserve Enterprise under its free-tier EULA with telemetry on"
description: "OpenObserve moves to the proprietary Enterprise build, free under 50 GB/day, accepting its EULA and telemetry, to get roles below admin."
tags: [decision, openobserve, licensing, telemetry, openfga]
generated:
  by: claude-opus/5.5
  at: 2026-12-09T09:08:45Z
status: stable
sources:
  - resource: "deployments/applications/services/openobserve.hcl"
  - resource: "deployments/applications/services/openfga.hcl"
related:
  - /decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md
verified:
  - by: human:JasperHG90
    at: 2026-12-09T13:09:25Z
---

# ADR 0045: Run OpenObserve Enterprise under its free-tier EULA with telemetry on

## Context

OpenObserve became the trace store in ADR 0043, on the open-source v1.2.0
build. That build has one role, admin. Every user can delete streams and
manage users and roles, including the Grafana user that
`tempo-to-openobserve` plans. Roles below admin exist only in the Enterprise
build, free under 50 GB of ingest a day under a proprietary EULA
(https://openobserve.ai/legal/enterprise-license/). The EULA requires usage
telemetry and lets OpenObserve revoke the free tier on 30 days' notice.

### Who this affects

- The operator, who runs and signs in to OpenObserve.
- Grafana and any future non-admin user, who get the `viewer` role.

## Decision

We run `public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0` with no
license key, OpenFGA on Postgres for roles, and `ZO_TELEMETRY = "true"`. We
accept the EULA and the telemetry it requires, because a `viewer` role that
can search traces but not delete streams or manage users is worth more here
than a fully open toolchain.

We rejected staying on the open-source build, which leaves every user an
admin. We rejected running Enterprise with `ZO_TELEMETRY = "false"`: it works
on the keyless build (spike:openobserve-enterprise/9), but it breaks the
EULA we would be relying on.

The telemetry is a Segment-style track event to `e1.zinclabs.dev` at start,
every 30 minutes and at stop. It sends the container hostname, OS, CPU and
memory, time zone, counts of orgs, users, streams and dashboards, and stream
sizes. It sends no emails, names of streams or services, span or log
content, or license key (spike:openobserve-enterprise/7). That is more than
the EULA's "ingestion metrics, cluster ID, and business contact info".

- The image **MUST** be pinned by tag and index digest.
- `ZO_TELEMETRY` **MUST** stay `"true"` while we rely on the free tier.
- OpenFGA **MUST** use a persistent datastore, never memory.
- Daily ingest **SHOULD** stay well under 50 GB. Nearing it reopens this.

## Consequences

### What becomes easier

- Grafana and other users get a role that can search but not destroy.
- Custom roles become possible, which `openobserve-dex-signin` uses to make
  the operator an admin through Vault.

### What becomes harder

- OpenObserve now needs OpenFGA running first. It panics at start without
  it, so the applications root registers it only after OpenFGA is healthy.
- An upgrade means checking a new EULA, not only a changelog.

### Risks we accept

- OpenObserve can change the terms or revoke the free tier. The way back is
  the open-source image on the same data, minus the roles.
- The telemetry tells a vendor the cluster's size and shape, and the
  container hostname.
- Five pattern files are still fetched from GitHub at start.

## Revisit when

- Daily ingest nears 50 GB, or the free tier's terms change.
- The open-source build gains roles below admin.
- The telemetry starts carrying names, emails or content.

## Corrections

- 2026-12-09: the image is pinned by index digest alone, with the tag v1.2.0
  in a comment. The podman driver refuses a reference with a tag and a digest.
