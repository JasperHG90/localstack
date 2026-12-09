---
type: plan
title: 'Plan: openobserve-enterprise'
description: Move OpenObserve to the Enterprise build (free under 50 GB/day) with OpenFGA for roles, so Grafana and other non-admin users get a viewer role that cannot delete streams or manage users.
slug: openobserve-enterprise
depends_on: [mlflow-to-openobserve]
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:25:30+00:00'
---

# openobserve-enterprise

Relayed from: none

## Intent

OpenObserve runs the open-source v1.2.0 build
(`deployments/applications/services/openobserve.hcl`). That build has one
role, admin, so the Grafana user `tempo-to-openobserve` plans could delete
streams and manage users. The operator chose to move to the Enterprise build
now, before `tempo-to-openobserve`, so Grafana gets a viewer role from the
start. Sign-in through Vault and Dex, and removing `oauth2-proxy-openobserve`,
are the stub `openobserve-dex-signin`, which depends on this ticket.

The outcome that shows it worked: OpenObserve reports `build_type:
enterprise`, root and Alloy's ingestion token still work, and a user with the
built-in `viewer` role can search traces but gets 403 on deleting a stream,
creating a user and editing a role, before and after restarting OpenFGA and
OpenObserve.

1. **The image.** public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0,
   pinned by tag and index digest, is multi-arch and runs on arm64
   (spike:openobserve-enterprise/1). `o2cr.ai` refuses anonymous pulls, so the
   ECR path it is. With no license key it reports a 50 GB/day limit and
   serves SSO and roles with no license 403 (spike:openobserve-enterprise/2).
2. **Telemetry stays on, and that needs a decision record.** The free tier's
   EULA (https://openobserve.ai/legal/enterprise-license/) is proprietary and
   requires usage telemetry: a track event to `e1.zinclabs.dev` at start,
   plus pattern fetches from GitHub (spike:openobserve-enterprise/2). The
   track events carry more than the EULA's "ingestion metrics, cluster ID,
   and business contact info": the container hostname, OS, CPU and memory,
   time zone, counts of orgs, users, streams and dashboards, and stream sizes,
   with a heartbeat every 30 minutes. They carry no emails, stream or service
   names, or span content (spike:openobserve-enterprise/7). `ZO_TELEMETRY =
   "false"` does stop them on the keyless build
   (spike:openobserve-enterprise/9), but the EULA requires telemetry, so the
   decision record names what is sent and the operator accepts it there. The
   jobspec sets `ZO_TELEMETRY = "false"` today; this ticket sets it to
   `"true"`. Accepting the EULA and its telemetry changes the toolchain's
   terms, so the build writes a draft decision record with kmctl's `new` tool
   (kind `decision`) in the same change. It names the rejected alternative
   (stay on the open-source build with admin-only users and oauth2-proxy),
   the 50 GB/day cap and the 30-day revocation, and says when to revisit.
3. **Roles need OpenFGA.** Enterprise checks roles against an OpenFGA server
   (`O2_OPENFGA_ENABLED`, `O2_OPENFGA_BASE_URL`); enabled with none running,
   OpenObserve panics at start (spike:openobserve-enterprise/2). OpenFGA runs
   as a new Nomad job on orangepi4a in the applications root, with host
   networking bound to `127.0.0.1`, so only OpenObserve on the same node
   reaches it and no firewall rule or OpenFGA key is needed. Its datastore is
   Postgres: database and role `openfga` in
   `deployments/applications/database.tf`, credentials at
   `default/openfga/postgres` in `deployments/applications/secrets.tf`, the
   way bifrost and openviking get theirs. A prestart task runs
   `openfga migrate`. Memory storage is out: every restart would drop each
   role binding.
4. **Root and Basic auth stay.** The root user and Basic auth keep working,
   which the applications root's
   ingestion-token provisioner (`openobserve-alloy-traces`, over SSH on
   `127.0.0.1:5080`) and Grafana's user both need. Alloy's ingestion token
   works the same on Enterprise, so `openobserve-alloy-traces` is unaffected.
5. **Memory.** orangepi4a had about 870 MB unallocated after OpenObserve and
   its proxy (`.okf/nodes/orangepi4a.md`). OpenFGA's reservation is set from a
   measurement and leaves room for Dex in `openobserve-dex-signin`.
   OpenObserve keeps 1024 MB. The Enterprise image's resident memory was not
   measured (spike:openobserve-enterprise/1), so the build records it after
   apply in `.okf/components/openobserve.md`.
6. **One apply.** Only the applications root changes: the `openfga` database,
   OpenFGA, and OpenObserve on the Enterprise image.
7. **The sibling plan.** `tempo-to-openobserve` (ready) plans an OpenObserve
   user `grafana` with "the lowest role the open-source build offers", which
   is admin. It must be revised to depend on this ticket and create that user
   with role `viewer`. This ticket does not edit that plan.

## Problems

- P1: The open-source build's only role is admin, so Grafana's planned user and every other user can delete streams and manage users and roles

## Goals

- G1: Grafana and other non-admin users get a role that can search traces but cannot delete streams or manage users and roles

## Outcomes

### O1: OpenObserve runs the Enterprise image, pinned by tag and digest, with telemetry on and a draft decision record accepting its EULA
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openobserve.hcl`, `cli/tests/test_openobserve.py`, `.okf/decisions/`
- checked by: `cli/tests/test_openobserve.py` pinning the ECR image with its digest and `ZO_TELEMETRY = "true"`; after apply `/config` reports `build_type: enterprise`, the root user still logs in and Alloy's ingestion token still ingests; `kmctl check` passes with the draft record
- seen by: operator

### O2: OpenFGA on a Postgres datastore enforces OpenObserve's roles, so a viewer can search but not delete streams or manage users and roles
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:deployments/applications/services/openfga.hcl`, `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/openobserve.hcl`, `new:cli/tests/test_openfga.py`
- checked by: a test that OpenFGA binds only to 127.0.0.1, uses the postgres datastore and migrates in a prestart task; live, a `viewer` user gets 200 on `_search?type=traces` and 403 on DELETE stream, POST users and PUT role, and still does after restarting OpenFGA and OpenObserve
- seen by: calling code

### O3: The knowledge bundle, the C4 diagram and the user docs describe OpenObserve on Enterprise with OpenFGA
- kind: support
- goal: G1
- fixes: P1
- needs: O2
- touches: `.okf/components/openobserve.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/placement.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `docs/how-to/send-traces-to-openobserve.md`
- checked by: `kmctl check` passing, and no page still describing the open-source build as current
- seen by: operator

## Could invalidate this plan

- OpenFGA state across restarts: does OpenObserve reuse the store and
  model it wrote earlier in a Postgres-backed OpenFGA? Yes: one store and
  one model across restarts of either or both, and role bindings held
  (spike:openobserve-enterprise/6). Not tested: losing `openobserve_data`
  while Postgres keeps the store, since OpenObserve finds its model through
  its own metadata.
- The swap on existing data: does the Enterprise image start on the
  open-source build's data and keep root, the traces and Alloy's ingestion
  token? Yes on local disk: root and a second user stayed admin, both found
  the earlier spans, and the `alloy` token still ingested and still got 401
  on search (spike:openobserve-enterprise/8). Not tested: reads from the
  SeaweedFS bucket after the swap. O1's live check covers that.
