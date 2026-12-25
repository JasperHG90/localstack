---
type: plan
title: 'Plan: loki-removal'
description: Remove Loki, its volume, bucket and credential and Alloy's Loki writer, now that Grafana is gone and OpenObserve holds the logs.
slug: loki-removal
status: draft
epic: grafana-to-openobserve
depends_on: [grafana-loki-removal]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:34:29+00:00'
---

# loki-removal

Relayed from: grafana-loki-removal, 2026-12-11. Operator, 2026-12-11: "Can we
remove loki?", after being told that nothing reads Loki since Grafana went and
that removing it deletes its 30 days of logs, which OpenObserve also holds.
That is consent to delete the data. Also: "GET THIS DONE".

## Intent

The operator decided on 2026-12-09 to retire Grafana and Loki.
`grafana-loki-removal` removed Grafana on 2026-12-11 and kept Loki, because
the operator's order named only Grafana and removing Loki deletes its bucket
and 30 days of logs (decision 0052). With Grafana gone, Loki's only reader is
the SSH-tunnel route in `docs/how-to/reach-prometheus-or-loki-directly.md`;
OpenObserve holds the same logs, since Alloy sends every line to both.

**Nothing else reads Loki: checked first, read-only.** Before any change the
builder greps the repo for Loki's address and job, reads the live Consul
catalog for anything that names `loki` besides Loki's own service, and
counts query requests in Loki's own logs (which OpenObserve's `nomad` stream
holds) over the window that stream reaches. R1 below.

**Removal.**

- Applications root: `nomad_job.loki` and
  `deployments/applications/services/loki.hcl`; the `loki` entry of the
  firewall map (`deployments/applications/services.tf`, five port-3100
  rules); the `loki` entry of `local.buckets` with its writer
  (`deployments/applications/storage.tf`), which drops
  `aws_s3_bucket.seaweedfs["loki"]`, `aws_iam_user.seaweedfs["loki"]`,
  `aws_iam_access_key.seaweedfs["loki"]` and
  `aws_iam_user_policy.seaweedfs["loki"]`; `loki` from the
  `seaweedfs_credentials` set (Vault KV `default/loki/seaweedfs`,
  `deployments/applications/secrets.tf`); `loki` from the OpenObserve
  cluster-overview job regex
  (`deployments/applications/openobserve/dashboards/cluster-overview.json`)
  and from the SeaweedFS alert text
  (`deployments/applications/openobserve/alerts/cluster-health.json`), which
  `terraform_data.openobserve_dashboards` and
  `terraform_data.openobserve_alerts` push again.
- Infrastructure root: the `loki_data` host volume and the `loki` role in
  `local.seaweedfs_keyless_jobs` (`deployments/infrastructure/services.tf`),
  which updates `nomad_job.seaweedfs` (a SeaweedFS restart); and in
  `deployments/infrastructure/services/alloy.hcl`, `loki.write "default"` and
  its two `forward_to` entries. `loki.source.journal` then forwards only to
  `otelcol.receiver.loki.journal`, and `loki.enrich "nomad_job"` only to
  `loki.process.nomad_trace_id`, which feeds `otelcol.receiver.loki.nomad`.
  The `nomad-allocs` sidecar, `discovery.file` and `loki.enrich` from
  `nomad-log-job-label` stay and now feed only OpenObserve. The `loki.*`
  component names stay: they are Alloy's log pipeline, not Loki.
- Comments that name Loki as running: the `.tf` comments, and HCL `#`
  comments outside heredocs in `embark.hcl`, `registry.hcl` and
  `backup-s3.hcl`. Two stale comments stay on purpose, because editing them
  is a write to a running system: the `config.toml` comment that embark's
  jobspec carries as template data (editing restarts embark), and the
  `host_volume` comment inside the deploy policy's `rules_hcl` heredoc in
  `deployments/infrastructure/machine_roles.tf` (editing rewrites a live
  Nomad policy; `.claude/rules/terraform-file-layout.md`). Both are named in
  the mention test's allow list with that reason.
- Tests: `new:cli/tests/test_loki_removed.py` fails when either root defines
  a Loki job, volume, bucket, writer, role, credential or port-3100 rule, when
  Alloy has a `loki.write` block or a `loki.write` forward, or when a scanned
  file names Loki the service outside history. `cli/tests/test_alloy.py`
  drops the Loki-writer pins and checks each source feeds only its
  OpenObserve leg. `cli/tests/test_observability_s3_clients.py`,
  `cli/tests/test_seaweedfs_buckets.py`,
  `cli/tests/test_seaweedfs_iam_config.py`, `cli/tests/test_backup_coverage.py`
  and `cli/tests/test_no_inline_config_docs.py` drop `loki`; the
  `jobspec-bucket-refs` exemption for `loki` in
  `cli/tests/test_jobspec_bucket_refs.py` goes. Captured fixtures
  (`cli/tests/fixtures/capture/`), TUI snapshots and the frozen Grafana parity
  record with the tests that read it are history and stay.
- Docs and knowledge: `docs/how-to/reach-prometheus-or-loki-directly.md`
  becomes a Prometheus-only how-to (renamed
  `new:docs/how-to/reach-prometheus-directly.md`, links updated);
  `docs/how-to/ship-python-logs-to-loki.md` becomes
  `new:docs/how-to/ship-python-logs-to-openobserve.md` with OpenObserve's
  query in place of LogQL; the keyless aws-sdk-go how-to and the workload
  identity explanation use the registry as their worked example; every other
  `docs/` and `.okf/` page that names Loki as running (summary, components,
  nodes, architecture, the observability C4 diagram and its PNG) is updated.
  `assets/` diagrams are out of scope, as they were for Grafana and Tempo.
  History stays: decision records, `.okf/log.md`, citations of past loop
  tickets and spikes whose names contain `loki` (for example
  `R13-rollout-loki-registry-keyless-minio` in the component pages'
  sources), the retired MinIO page `.okf/components/minio.md`, and a
  sentence that says Loki was routed, ran or was removed in the past tense.
  A draft kmctl decision record says OpenObserve is the only log store and
  Loki's 30 days of logs were deleted on the operator's word.

The dash has no Loki tile (`deployments/applications/services/dash/tiles.json`
names none), so the dash does not change; the live check confirms it.

**Applying, one step at a time.** `openobserve-dex-signin` was applied live
before it landed; it is on `main` since `29ccd1bde`, so a plan from this
branch after a rebase no longer rolls Dex back. Every apply is still a saved
plan with `-target` limited to this ticket's resources
(`.claude/skills/onboard-repo/SKILL.md`, section 4), because the order below
matters and a full plan would also pick up any other ticket applied from its
branch. The applies run from this ticket's worktree, rebased on `main`,
before landing, in this order:

1. Infrastructure, `-target=nomad_job.alloy`: Alloy stops writing to Loki.
   Check every Alloy alloc runs with no write errors and OpenObserve's
   `nomad` and `journald` streams keep growing.
2. Applications, `-target` `nomad_job.loki` and `null_resource.firewall["loki"]`:
   Loki stops. A destroyed `nomad_job` stays listed dead until Nomad's GC.
3. Empty the `loki` bucket with Loki's own static key
   (`default/loki/seaweedfs`, scoped to that bucket) and `mc`, recording
   object count and bytes first. This is the one irreversible step.
4. Applications, `-target` the bucket, the `loki` IAM user, key and policy,
   `vault_kv_secret_v2.seaweedfs_credentials["loki"]`,
   `terraform_data.openobserve_dashboards` and
   `terraform_data.openobserve_alerts`.
5. Infrastructure, `-target` `nomad_dynamic_host_volume.loki_data`,
   `nomad_job.seaweedfs` and any job whose comment edit shows in the plan.
   Last, because restarting SeaweedFS would fail an applications plan that
   reads IAM. If Nomad refuses to delete `loki_data` while the dead alloc
   claims it, run `nomad system gc` and apply again.
6. Delete the five port-3100 ufw rules on ubuntu (192.168.2.47), and any rule
   there for Loki's gRPC port 9095, by hand:
   destroying `null_resource.firewall["loki"]` removes no rule
   (`.okf/components/terraform-roots.md`).

Each saved plan may hold only the resources its step names, each destroyed or
updated as described. Anything else stops the apply. After the last
step, a full plan in each root (not applied) shows no Loki resource, and
every other change it lists is accounted for in the verdict. The branch is
rebased on `main` right before landing.

The outcome that shows it worked: `nomad job status loki` shows it dead or
absent; every Alloy alloc runs with no write errors; OpenObserve's `nomad`
stream gets new lines with `nomad_job` set and its `journald` stream new
lines after the apply; the dash shows no Loki tile; targeted plans in both
roots show no Loki resource; and `cli/tests/test_loki_removed.py` passes.

## Problems

- P1: Loki still runs and Alloy still writes to it, though nothing in the cluster reads it

## Goals

- G1: OpenObserve is the only log store

## Outcomes

### O1: Before any change, nothing but Alloy talks to Loki
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `consul catalog services`, `deployments/infrastructure/services/alloy.hcl`
- checked by: a spike that greps the repo, reads the live Consul catalog and counts Loki query requests in OpenObserve's copy of Loki's logs over 7 days
- seen by: operator

### O2: Loki and everything that exists only for it are removed from both roots, the tests and the docs, and OpenObserve still receives every log line
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services.tf`, `deployments/applications/services/loki.hcl`, `deployments/applications/storage.tf`, `deployments/applications/secrets.tf`, `deployments/applications/README.md`, `deployments/applications/openobserve/alerts/cluster-health.json`, `deployments/applications/openobserve/dashboards/cluster-overview.json`, `deployments/applications/services/embark.hcl`, `deployments/applications/services/registry.hcl`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/services/alloy.hcl`, `deployments/infrastructure/services/backup-s3.hcl`, `new:cli/tests/test_loki_removed.py`, `cli/tests/test_alloy.py`, `cli/tests/test_observability_s3_clients.py`, `cli/tests/test_seaweedfs_buckets.py`, `cli/tests/test_seaweedfs_iam_config.py`, `cli/tests/test_backup_coverage.py`, `cli/tests/test_no_inline_config_docs.py`, `cli/tests/test_jobspec_bucket_refs.py`, `docs/how-to/reach-prometheus-or-loki-directly.md`, `new:docs/how-to/reach-prometheus-directly.md`, `docs/how-to/ship-python-logs-to-loki.md`, `new:docs/how-to/ship-python-logs-to-openobserve.md`, `docs/how-to/give-an-aws-sdk-go-service-keyless-seaweedfs-access.md`, `docs/how-to/give-a-job-keyless-seaweedfs-access.md`, `docs/how-to/narrow-the-monitoring-firewall-rules.md`, `docs/explanation/workload-identity.md`, `docs/explanation/why-monitoring-is-not-behind-the-edge.md`, `docs/reference/monitoring.md`, `docs/reference/python-observability.md`, `docs/reference/edge-routes.md`, `docs/reference/gcs-backups.md`, `docs/reference/openviking.md`, `docs/README.md`, `README.md`, `.okf/summary.md`, `.okf/architecture/cluster-c4.md`, `.okf/architecture/cluster-c4/observability.drawio`, `.okf/architecture/deployment-layers.md`, `.okf/components/observability-pipeline.md`, `.okf/components/monitoring-stack.md`, `.okf/components/openobserve.md`, `.okf/components/seaweedfs.md`, `.okf/components/host-firewall.md`, `.okf/components/host-volumes.md`, `.okf/components/terraform-roots.md`, `.okf/components/workload-identity-chain.md`, `.okf/components/gcs-backups.md`, `.okf/components/edge-proxy.md`, `.okf/components/container-registry.md`, `.okf/components/tailscale-subnet-router.md`, `.okf/components/index.md`, `.okf/nodes/ubuntu.md`, `.okf/nodes/firebat.md`, `.okf/nodes/jetson-orin-nano.md`, `.okf/nodes/orangepi4a.md`, `.okf/nodes/radxa-dragon-q6a.md`, `.okf/nodes/placement.md`, `.okf/nodes/index.md`, `.okf/practices/plan-premise-sweep.md`, `.okf/practices/ufw-rules-outside-user-rules.md`
- checked by: `cli/tests/test_loki_removed.py`, `uv run --directory cli pytest`, `just pre_commit`, `kmctl check`, the targeted saved plans, and after the apply: the loki job dead or absent, Alloy healthy with no write errors, new `nomad` lines with `nomad_job` and new `journald` lines in OpenObserve, no Loki tile on the dash
- seen by: operator

### O3: A draft decision record says OpenObserve is the only log store and Loki's logs were deleted on the operator's word
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `.okf/decisions/index.md`
- checked by: `kmctl check` passing with the new draft record listed in `.okf/decisions/index.md`
- seen by: operator

## Could invalidate this plan

- R1: Something besides Alloy still reads or writes Loki (a job outside this repo, a Consul consumer, or a person or tool querying its API), so removing it breaks that reader. Settled by spike:loki-removal/5: no reader in the repo, Consul or Nomad; Loki's only query since Grafana stopped was nomad-log-job-label's live check.
- R2: The `loki` bucket cannot be emptied with Loki's own static key (the key no longer works, or it cannot list and delete), so step 3 needs the SeaweedFS admin key instead; its size is unknown until listed. Settled by spike:loki-removal/2: the key lists 16,482 objects, 1,399,285,741 bytes (1.30 GiB), sees no other bucket, and can put and delete a probe object.
