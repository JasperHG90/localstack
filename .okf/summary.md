---
type: summary
title: "Summary"
description: "The whole project in at most 500 words: what the knowledge says, citing the concepts; start here."
generated:
  by: claude-opus/5.5
  at: 2026-10-20
tags: [summary]
---

# Summary

## The project

This repository builds a homelab: five computers
running Consul, Vault, Nomad and Podman, plus
[one MacBook](/nodes/macbook.md). The
operator runs it for the household and their work. A few Vault users reach its web
apps by single sign-on.
[firebat](/nodes/firebat.md) carries every control-plane service, and four
arm64 workers each hold a fixed set of jobs, as [node
placement](/nodes/placement.md) shows.

## How it works

[Three layers](/architecture/deployment-layers.md) deploy the cluster:
[Ansible](/components/bootstrap.md) installs the HashiStack and hands
Vault its tokens, then [two Terraform roots](/components/terraform-roots.md)
run the shared services and the workloads. No layer reads another's state. A
later layer finds what an earlier one made by a fixed name in Vault or Consul,
or by a literal kept equal by hand, so a wrong order shows up as a denied read
or a job that cannot be placed. [C4 diagrams](/architecture/cluster-c4.md)
show every Nomad job, and a test fails when one is missing.

Jobs prove who they are to Vault through [the workload identity
chain](/components/workload-identity-chain.md), and people sign in through
[Vault's OIDC provider](/components/vault-oidc-provider.md). One [HAProxy
edge](/components/edge-proxy.md) on firebat terminates TLS for every lab name.
The [localstack CLI](/components/localstack-cli.md) logs the operator in
and brokers short-lived tokens.

## What it has settled

Least privilege runs through the decisions.
A job that needs more gets its own Vault role rather than a wider shared
policy ([ADR 0006](/decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md)).
Short-lived credentials from Vault beat static ones
([ADR 0005](/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md)),
and where a static key cannot be avoided, no policy beside it pretends
otherwise ([ADR 0007](/decisions/0007-openviking-static-key-has-no-claim-policy.md)).
A surface that cannot sign a person in comes down
([ADR 0009](/decisions/0009-openviking-has-no-browser-surface.md)), and Login
MFA names the userpass mount so other sign-in paths keep working
([ADR 0011](/decisions/0011-login-mfa-enforcement-names-the-userpass-mount.md)).

The household must not depend on the cluster, so lab names resolve from
public DNS ([ADR 0003](/decisions/0003-lab-names-resolve-from-public-dns.md)).
The practices teach one lesson: a passing validate, a catalog
entry or an applied-looking rule proves nothing. [Write-only credential
chains](/practices/terraform-write-only-credentials.md), [ufw
rules](/practices/ufw-rules-outside-user-rules.md) and [vision
models](/practices/openviking-vision-models.md) each failed quietly until
measured.

## Where it stands

All eleven manifesto invariants have a passing test. Open gaps:

- [SeaweedFS](/components/seaweedfs.md) replaced
  [MinIO](/components/minio.md), through the
  [GCS backups](/components/gcs-backups.md)
  ([ADR 0018](/decisions/0018-remove-minio.md)).
- OpenViking started over as `lab`/`jasper`
  ([ADR 0021](/decisions/0021-openviking-starts-over-on-a-v2-store.md)).
  A re-index carried the kept trees over
  ([ADR 0022](/decisions/0022-openviking-carry-over-copies-storage-and-re-indexes.md)).
- CI and the operator's laptop write `ov-sync` with Vault identity tokens
  swapped at SeaweedFS STS
  ([ADR 0028](/decisions/0028-ci-syncs-repo-folders-to-ov-sync-with-a-manifest-and-a-vault-identity-token.md),
  [ADR 0034](/decisions/0034-local-ovsq-syncs-use-a-keyless-operator-sts-role-not-a-static-key.md)).
  A [JetStream queue](/components/ov-sync-consumer.md) carries files into
  OpenViking
  ([ADR 0026](/decisions/0026-repo-docs-reach-openviking-through-a-webhook-receiver-a-jetstream-queue-and-a-consumer.md)).
  Pushes that change `.okf/` Markdown also become memories
  ([ADR 0063](/decisions/0063-openviking-memories-come-from-repo-pushes-not-agent-sessions.md)).
- [agentgateway](/components/agentgateway.md) replaced Bifrost.
  [llm-guard](/components/llm-guard.md) scores prompts and blocks nothing yet.
  Callers use one name and Vault tokens
  ([ADR 0065](/decisions/0065-model-calls-go-through-agentgateway-and-callers-sign-in-with-vault-tokens.md)).
- [OpenObserve](/components/openobserve.md) replaced MLflow
  ([ADR 0043](/decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md))
  and is the only trace
  ([ADR 0054](/decisions/0054-remove-tempo-without-a-soak-openobserve-is-the-only-trace-store.md))
  and log store
  ([ADR 0058](/decisions/0058-remove-loki-openobserve-is-the-only-log-store.md)),
  on Enterprise
  ([ADR 0045](/decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md)).
  Dashboards, alerts: JSON in git
  ([ADR 0046](/decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md),
  [ADR 0050](/decisions/0050-openobserve-alerts-are-json-files-in-git-pushed-on-every-apply-and-send-to-telegram.md)),
  fed only queried metrics
  ([ADR 0048](/decisions/0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md)).
  No Grafana
  ([ADR 0052](/decisions/0052-remove-grafana-without-a-soak-openobserve-is-the-only-dashboard-and-alert-ui.md)).
  Sign-in uses Dex
  ([ADR 0057](/decisions/0057-openobserve-signs-people-in-through-dex-in-front-of-vault.md)).
- The cluster maintainer runs [outside Nomad](/nodes/orange-pi-rv2.md)
  ([ADR 0072](/decisions/0072-the-cluster-maintainer-runs-on-a-risc-v-board-outside-nomad.md)).
- Only agentgateway uses Vault's leased Postgres users
  ([ADR 0060](/decisions/0060-the-postgres-database-engine-lives-in-the-applications-root.md)).
- The manifesto's values await the operator.

The bundle records no Postgres restore.
