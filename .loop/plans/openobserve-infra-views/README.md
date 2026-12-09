---
type: plan
title: 'Plan: openobserve-infra-views'
description: Fill OpenObserve's Infra > Hosts page with a new Nomad system job running the OpenTelemetry Collector contrib image with only the hostmetrics receiver, sending the few system_* metrics the page reads over OTLP with Alloy's existing ingest-only token.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:31:30+00:00'
slug: openobserve-infra-views
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-infra-views

Relayed from: none

## Intent

OpenObserve's Infra > Hosts page says "No host telemetry visible". The
operator wants it filled. The page reads OpenTelemetry hostmetrics names
(`system_*`) with the resource attributes `host.name` and `os.type`
(spike:openobserve-infra-views/2). Alloy v1.19.2 cannot produce them: it has
no `otelcol.receiver.hostmetrics` at any stability level
(spike:openobserve-infra-views/1), and its `prometheus.exporter.unix` gives
`node_*` names the page does not read, about 275 streams of them
(spike:openobserve-infra-views/3). So, by the operator's decision of
2026-12-09, a new Nomad system job does it.

1. **The job.** `new:deployments/infrastructure/services/otel-hostmetrics.hcl`,
   registered as `nomad_job.otel_hostmetrics` in
   `deployments/infrastructure/services.tf`, runs on every node with the
   OpenTelemetry Collector contrib image
   `ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f`,
   pinned by digest alone with the tag `0.166.0` in a comment (the podman
   driver refuses a reference with both, as
   `deployments/applications/services/openobserve.hcl` records). That index
   lists linux/amd64 and linux/arm64, and firebat is amd64 and the other four
   nodes arm64 (`.okf/nodes/placement.md`, spike:openobserve-infra-views/6).
   The collector runs as the image's user, uid 10001. Its config has one
   receiver, `host_metrics`, with `root_path: /hostfs`, `/` bound read-only
   at `/hostfs`, and host networking: in that shape a container reported the
   host's interfaces, filesystems and node name, not its own
   (spike:openobserve-infra-views/3 with Alloy,
   spike:openobserve-infra-views/6 with this collector, both under docker).
   The components use their current names, `host_metrics`, `otlp_http` and
   `basic_auth`; the old aliases (`hostmetrics`, `otlphttp`, `basicauth`)
   log deprecation warnings in 0.166.0. A resource processor sets
   `host.name` to the Nomad node name (`node.unique.name`) and `os.type` to
   `linux`. The one exporter is OTLP/HTTP to
   `http://192.168.2.29:5080/api/default` with Basic auth. It opens no port
   and needs no firewall rule: OpenObserve already admits all five nodes on
   5080. Memory: memory oversubscription is off on this cluster, so the
   scheduler drops `memory_max` and `memory` is the hard cgroup limit
   (`.okf/nodes/orangepi4a.md`). Uncapped, the collector peaked at 198 MiB in
   its first 90 seconds because Go's GC put off collecting
   (spike:openobserve-infra-views/6). So the job sets `memory = 128` with no
   `memory_max`, the env `GOMEMLIMIT=100MiB`, and a `memory_limiter`
   processor first in the pipeline (`check_interval: 1s`, `limit_mib: 100`,
   `spike_limit_mib: 20`; pipeline `[memory_limiter, resource/host, batch]`).
   Under a hard 128 MiB cap in that shape it ran 10 minutes with no OOM kill
   and no restart, peaked at 55 MiB, and still sent the six streams
   (spike:openobserve-infra-views/9). These 128 MB add to Alloy's 128 on every
   node. The session's Nomad token cannot read nodes, so unallocated memory
   comes from `nomad_client_unallocated_memory` on live Prometheus. On
   2026-12-09 every node had at least 128 MB: ubuntu 136, radxa 534,
   orangepi4a 680, jetson 1283, firebat 9243
   (spike:openobserve-infra-views/10). ubuntu keeps 8 MB after this job.
   Right before the apply the builder reruns that query, records all five
   numbers in `.okf/components/observability-pipeline.md`, and stops instead
   of applying if any node is under 128 MB.
2. **Only what the page reads.** The scrapers are cpu, load, memory,
   filesystem and network, each with every metric disabled except the ones
   the page reads: `system_cpu_time`, `system_cpu_load_average_15m`,
   `system_memory_usage`, `system_memory_utilization`,
   `system_filesystem_usage` and `system_network_io`
   (spike:openobserve-infra-views/2). Per-metric `enabled: false` leaves
   exactly those six streams and no resource or scope streams
   (spike:openobserve-infra-views/6), against 275 for the node exporter route.
   The disk scraper stays off, because the page's disk column reads
   `system_filesystem_usage`. The filesystem scraper needs
   `include_virtual_filesystems: true`: with the default it sent no points
   and logged nothing (spike:openobserve-infra-views/4). It then excludes
   mount points matching `^/run/.+` and `^/var/lib/(docker|containers)/.+`
   (container network namespaces and overlay mounts, which also give uid
   10001 permission errors) and the pseudo filesystem types spike 6 listed
   (autofs, binfmt_misc, bpf, cgroup, cgroup2, configfs, debugfs, devpts,
   devtmpfs, fusectl, hugetlbfs, iso9660, mqueue, nsfs, proc, procfs, pstore,
   rpc_pipefs, securityfs, selinuxfs, squashfs, sysfs, tracefs, tmpfs). A
   test pins the metric set and the filesystem filters.
3. **The token.** The job reuses Alloy's ingest-only token, as the operator
   asked, at a path its own Vault policy already allows: the `nomad-workloads`
   policy grants a job only `secret/data/<namespace>/<job_id>/*`, so the job
   cannot read `default/alloy/openobserve`. Following ADR 0044, the
   infrastructure root writes a placeholder at
   `default/otel-hostmetrics/openobserve` in
   `deployments/infrastructure/secrets.tf` (`ignore_changes`, `disable_read`,
   non-empty), and the applications root gets a second `terraform_data` in
   `deployments/applications/secrets.tf` that runs
   `scripts/openobserve_mint_ingest_token.sh` with token name `alloy`. The
   script finds the existing token and patches the same value into the new
   path, minting nothing. The new block `depends_on`
   `terraform_data.openobserve_alloy_token`: after a wipe of
   `openobserve_data`, two blocks running in parallel would both find no
   token and both POST, and the second would get 400 and fail the apply. The
   job renders it into `secrets/` with
   `change_mode = "restart"`. Until the applications apply, OpenObserve
   answers 401 and only this job's batches drop. Rotating Alloy's token now
   means renaming the token in both `terraform_data` blocks;
   `.okf/components/openobserve.md` says so.
4. **Knowledge.** A new agent on every node changes the toolchain, so the
   builder writes a draft decision record (kmctl `new`, kind `decision`):
   the contrib collector for host metrics, rejecting Alloy's `node_*` route
   and the experimental `alloy otel` engine. The pipeline and OpenObserve
   component pages gain the job, its token path and its memory.
5. **Out of scope.** Infra > Databases: its rows come from database client
   spans and `ZO_DB_MONITORING_ENABLED`, and `postgresql_*` metrics only
   decorate them (spike:openobserve-infra-views/2). The operator keeps
   Postgres health on the rebuilt Postgres dashboard. The eBPF network flows
   are out too.

The outcome that shows it worked: after both applies, Infra > Hosts lists
all five nodes by Nomad name with `os_type=linux` and CPU, memory, disk and
load filled, and OpenObserve holds six `system_*` metrics streams.

## Problems

- P1: No `system_*` host metrics reach OpenObserve, and Alloy v1.19.2 cannot produce them, so Infra > Hosts is empty
- P2: No job besides Alloy can read the ingest-only token, because Vault grants each job only its own KV prefix

## Goals

- G1: The operator sees every node's CPU, memory, disk, load and network in OpenObserve's Hosts page, at a cost of a handful of streams
- G2: Host metrics reach OpenObserve with the existing ingest-only token and no new credential

## Outcomes

### O1: Alloy's ingestion token is patched into a KV path the host metrics job can read
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/secrets.tf`, `deployments/applications/secrets.tf`, `.okf/components/openobserve.md`
- checked by: tests that the infrastructure root writes a non-empty placeholder at `default/otel-hostmetrics/openobserve` with `ignore_changes` and `disable_read`, and that a second `terraform_data` runs the mint script with that path and token name `alloy` and `depends_on` `terraform_data.openobserve_alloy_token`; after the applications apply, the KV value equals `default/alloy/openobserve` and OpenObserve lists still one `alloy` token
- seen by: nobody

### O2: A system job on every node sends six host metrics to OpenObserve and fills Infra > Hosts
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:deployments/infrastructure/services/otel-hostmetrics.hcl`, `deployments/infrastructure/services.tf`, `new:cli/tests/test_otel_hostmetrics.py`, `.okf/components/observability-pipeline.md`
- checked by: tests that the image is the pinned digest alone, the job is a system job with host networking, `/` bound read-only at `/hostfs`, `memory = 128` with no `memory_max`, env `GOMEMLIMIT=100MiB`, and a `memory_limiter` processor (`check_interval` 1s, `limit_mib` 100, `spike_limit_mib` 20) first in the metrics pipeline, the only receiver is `host_metrics` with `root_path` `/hostfs`, exactly the six enabled metrics and the filesystem filters, `host.name` comes from the Nomad node name, and the token is read from `secrets/` into `basic_auth` on `otlp_http`; after both applies, Infra > Hosts lists all five nodes, each node's memory total matches `free -b` on that node, its `/` size matches `df`, OpenObserve holds six `system_*` streams, and no allocation of the job shows an OOM kill or restart a day later; radxa's and orangepi4a's unreserved memory recorded before the apply
- seen by: operator

## Could invalidate this plan

- R1: Alloy v1.19.2 cannot produce the `system_*` metrics the Hosts page reads. Settled as real by spike:openobserve-infra-views/1 (no `otelcol.receiver.hostmetrics` at any stability level) and absorbed: the operator chose a separate OpenTelemetry Collector contrib job. Settled for the changed plan by spike:openobserve-infra-views/8 (exit 0, 9/9 under docker: six streams, Hosts list with os_type linux, page memory 53.93% vs host 53.70% from MemAvailable, page total equal to MemTotal, filesystems and interfaces equal to the host, RSS median 54 MiB with a 199 MiB startup peak). Podman is checked after the apply by O2's row.
- R2: The Hosts page needs more than hostmetrics. Settled for Hosts by spike:openobserve-infra-views/2: the list and columns read `system_cpu_load_average_15m`, `system_cpu_time`, `system_memory_usage`/`utilization`, `system_filesystem_usage` and `system_network_io` with `host.name` and `os.type`, and only the optional Dependencies view needs eBPF. Databases needs traces, so the operator moved it out of scope. Settled for the changed plan by spike:openobserve-infra-views/8 (exit 0, 9/9 under docker: six streams, Hosts list with os_type linux, page memory 53.93% vs host 53.70% from MemAvailable, page total equal to MemTotal, filesystems and interfaces equal to the host, RSS median 54 MiB with a 199 MiB startup peak). Podman is checked after the apply by O2's row.
- R3: Under Nomad's rootful podman driver the collector sees the host as it did under docker in spike 6 (interfaces, filesystems, node name and memory totals of the host, not of its container). The spikes ran docker only, because podman is not installed where they run, and spike 6's memory-total check compared nothing because its PromQL returned no series. A rerun with that check fixed is planned; podman equivalence is checked after apply by O2's row: Infra > Hosts lists five hosts whose memory totals match `free` on each node. Settled for the changed plan by spike:openobserve-infra-views/8 (exit 0, 9/9 under docker: six streams, Hosts list with os_type linux, page memory 53.93% vs host 53.70% from MemAvailable, page total equal to MemTotal, filesystems and interfaces equal to the host, RSS median 54 MiB with a 199 MiB startup peak). Podman is checked after the apply by O2's row.
- R4: The contrib image's index digest does not carry both linux/amd64 and linux/arm64, or the collector does not fit a hard memory limit small enough to place on every node next to Alloy. The image is settled by spike:openobserve-infra-views/6: index `sha256:3e18fe04...41ad7f` (0.166.0) lists linux/amd64 and linux/arm64. Memory is settled by spike:openobserve-infra-views/9 (exit 0, 12/12): under a hard 128 MiB cap with `GOMEMLIMIT=100MiB` and `memory_limiter` first in the pipeline, the collector ran 10 minutes with no OOM kill or restart, peaked at 55 MiB against 199 MiB uncapped (spike:openobserve-infra-views/8), and still sent the six streams. Oversubscription is off, so this job's `memory = 128` adds to Alloy's 128 on every node; whether radxa and orangepi4a have 128 MB unreserved is read from Nomad node stats before the apply and recorded, and the builder stops if either does not. Spike 9 ran once under docker on amd64, not podman or arm64; a restart loop would show in O2's after-apply check. Placement on every node is settled by spike:openobserve-infra-views/10 (all five nodes ≥ 128 MB unallocated, ubuntu at 136).
- R5: The hostmetrics receiver cannot disable the unread metrics per metric, or OpenObserve creates streams beyond the six. Settled by spike:openobserve-infra-views/6: per-metric `enabled: false` left exactly the six streams the page reads, with no resource or scope streams, once the filesystem scraper had `include_virtual_filesystems: true` (an earlier run, cited in the intent, sent nothing without it). Settled for the changed plan by spike:openobserve-infra-views/8 (exit 0, 9/9 under docker: six streams, Hosts list with os_type linux, page memory 53.93% vs host 53.70% from MemAvailable, page total equal to MemTotal, filesystems and interfaces equal to the host, RSS median 54 MiB with a 199 MiB startup peak). Podman is checked after the apply by O2's row.
