---
type: node
title: orangepi4a, the storage node
description: "The Orange Pi 4A (192.168.2.29) holds SeaweedFS on a 1 to 3.5 TiB volume and runs ov-dash in the room the retired phoenix job left, and MLflow beside it. Memory is its limit, several jobs hardcode its address even where a Consul lookup exists, and losing it takes every bucket, so Loki and Tempo cannot flush and the registry cannot serve a blob."
tags: [node, orangepi4a, orange-pi, arm64, minio, ov-dash, mlflow, storage, nvme]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: inventory
    resource: bootstrap/inventory/cluster.ini
  - id: dns-playbook
    resource: bootstrap/playbooks/configure_dns.yml
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: apps-services
    resource: deployments/applications/services.tf
  - id: seaweedfs-jobspec
    resource: deployments/infrastructure/services/seaweedfs.hcl
  - id: haproxy-jobspec
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: ov-dash-jobspec
    resource: deployments/applications/services/ov-dash.hcl
  - id: alloy-jobspec
    resource: deployments/infrastructure/services/alloy.hcl
  - id: alloy-128mb
    resource: deployments/infrastructure/services/alloy.hcl
  - id: phoenix-retired
    resource: deployments/applications/services.tf
  - id: ov-dash-deployed
    resource: deployments/applications/services/ov-dash.hcl
  - id: mlflow-jobspec
    resource: deployments/applications/services/mlflow.hcl
  - id: nvme-howto
    resource: docs/how-to/move-orange-pi-os-to-nvme.md
---

# orangepi4a, the storage node

orangepi4a runs the cluster's object store, SeaweedFS since the 2026-10-20
cutover. MinIO ran here until `minio-removal` removed it the same day
([MinIO](/components/minio.md)). The cross-node picture is
[node placement](/nodes/placement.md).

| Fact | Value | Source |
|---|---|---|
| Names | inventory `orange_pi_4a` (also its Consul node name), Nomad `orangepi4a`, SSH user `orangepi` | `bootstrap/inventory/cluster.ini` |
| Address | `192.168.2.29` | same |
| Board | Orange Pi 4A (from the inventory name) | same |
| OS and arch | Ubuntu jammy, arm64 | U4 plan |
| RAM, CPU | not recorded | |
| Storage | `seaweedfs_data` declares 1.0 to 3.5 TiB. A procedure for moving an Orange Pi's OS to NVMe exists, but whether it ran on this node is not recorded | `deployments/infrastructure/services.tf`, `docs/how-to/move-orange-pi-os-to-nvme.md` |
| Nomad | client, pool `default`, no node class, worker reservation (500 MHz, 512 MB, 10 GB) | [placement](/nodes/placement.md) |
| Tailnet | not on it, `tailscaled` stopped | `bootstrap/playbooks/configure_tailscale.yml` |

## What runs here

| Job | Ports | Why here |
|---|---|---|
| `seaweedfs` (1000 MHz, 512 MB) | 8333 S3, 9327 metrics | Literal `value = "orangepi4a"` in `seaweedfs.hcl`, held by the `seaweedfs_data` volume. Replaced MinIO on 2026-10-20. See [SeaweedFS](/components/seaweedfs.md). Its `receiver` sidecar (100 MHz, 96 MB) owns the network namespace and the ports, and listens on loopback 20500 for the filer webhook ([ov-sync-consumer](/components/ov-sync-consumer.md)). |
| `ov-dash` (200 MHz, 512 MB, one alloc) | 4182 | `ov_dash_hostname = "orangepi4a"` in `deployments/applications/services.tf`. It would otherwise run next to OpenViking, but radxa had 598 MB free and its stateful neighbors there are pinned by volumes. ov-dash holds nothing on disk, so it moved, at the cost of a LAN hop to 1933 (`ov-dash.hcl` header, commit `30292e2`). See [ov-dash](/components/ov-dash.md). |
| `mlflow` (1000 MHz, 1536 MB, one worker) | 5050 | Literal `value = "orangepi4a"` in `mlflow.hcl`. The operator picked the node with the most unreserved memory, 2024 MB and 9128 MHz before MLflow (`spike:mlflow-tracing/5`). Raised from 768 MB on 2026-12-03 after OOM kills, leaving 488 MB unreserved (`spike:mlflow-oom/1`). It holds nothing on disk: Postgres, the `mlflow` bucket and Vault KV keep its state. See [MLflow](/components/mlflow.md). |

The system jobs `node-exporter` and `alloy` run here too.

Host volume: `seaweedfs_data`, 1.0 to 3.5 TiB, the largest in the cluster.

History: MinIO (5000 MHz, 2560 MB) ran here until `minio-removal` on
2026-10-20. Its `minio_data` volume and the data on it were deleted the same
day in `minio-volume-destroy`.

History: the `phoenix` tracing job ran here until `74fc590` retired it on
2026-09-09. ov-dash took its place the same day.

## Firewall rules that name this node

| Rule | Where |
|---|---|
| Worker base ports (SSH, Consul, Nomad, `20000:32000`) from `192.168.0.0/16` | `bootstrap/playbooks/configure_network.yml` |
| `seaweedfs` 8333 and 9327 from the LAN, `node_exporter_orangepi4a` 9100 from `.47` | `deployments/infrastructure/services.tf` |
| `ov_dash` 4182 from `.30` only | `deployments/applications/services.tf` |
| `mlflow` 5050 from `.30` only | `deployments/applications/services.tf` |

As a caller, `192.168.2.29` is admitted by Loki (3100) and Tempo (4317, 4318)
on ubuntu, for this node's Alloy, and by OpenViking (1933) on radxa, for
ov-dash.

## What dials it by literal address

The applications root looks SeaweedFS up in the Consul catalog
(`data.consul_service.seaweedfs`), but several jobs also write `192.168.2.29`
out by hand, so a move does not follow the lookup:

- `loki.hcl`, `tempo.hcl` and `registry.hcl` follow the lookup: since
  2026-10-20 all three take `s3_host` from `data.consul_service.seaweedfs`
  for the STS exchange and the S3 endpoint on 8333, and name no address by
  hand.
- `backup-s3`'s and `restore-s3`'s `seaweedfs_host`, and the `seaweedfs`
  firewall entry in `deployments/infrastructure/services.tf`.
- HAProxy's `s3` (SeaweedFS, 8333), `ovdash` and `mlflow` backends, and
  Prometheus's scrape targets.
- `mlflow.hcl`'s constraint and service address. Its S3 endpoint follows the
  Consul lookup.

OpenViking also takes its S3 address from `data.consul_service.seaweedfs`
and names no literal.

## Quirks and traps

- **DNS falls back past the router.** NetworkManager writes
  `/etc/resolv.conf` here, not a `127.0.0.53` stub. `configure_dns.yml` adds
  `1.1.1.1` and `9.9.9.9` after the router and keeps `search home`
  ([ADR 0033](/decisions/0033-networkmanager-nodes-get-public-fallback-resolvers.md)).
  A container keeps the copy made when it was created, so restart
  host-network jobs after changing it.
- **ov-dash was stopped once for memory.** SeaweedFS needed its 512 MB while
  MinIO held 2560 MB (`spike:seaweedfs-service/4`). `minio-removal` started
  ov-dash again on 2026-10-20, once MinIO was gone.
- **The SSH host key changed.** On 2026-10-20, `ssh orangepi@192.168.2.29`
  failed host key verification. Terraform's firewall provisioner does not
  check host keys, so it still connects. Confirm the new key before
  trusting it.
- **Memory is the limit.** It had 72 MB free before phoenix left
  (`deployments/applications/services.tf`, the comment on `nomad_job.ov_dash`).
  Alloy's 256 MB reservation once could not place here, so this node shipped
  no logs while the other four looked healthy. Alloy now reserves 128 MB
  (commit `daf8619`). The `memory_max = 256` beside it grants nothing, because
  oversubscription is off at the server. `alloy.hcl` and that commit say the
  opposite, and the measurement in `embark.hcl` wins.
- **Apply ov-dash after phoenix is gone.** Terraform draws no edge between a
  destroy and an unrelated create, so a new job can register while the old
  one still holds memory. Nomad parks a blocked evaluation, which looks like a
  broken deploy and heals itself.
- **If the NVMe move was done, the SD card stays in.** The how-to copies the
  root filesystem to NVMe and points `rootdev=UUID=` in the SD card's
  `/boot/orangepiEnv.txt` at it, so the SD card still boots the machine. The
  repo does not record whether this node was migrated. Check `lsblk` before
  pulling the card.
- **SSH host key changed.** On 2026-07-31 SSH refused the node with `REMOTE
  HOST IDENTIFICATION HAS CHANGED` (U1 plan), again on 2026-08-22 (SY1 plan
  review). The cause is not recorded. Check the key before trusting it.
- **Stale apt cache.** U4 found this node still offering Consul `1.22.6-1`
  as its candidate while the repo listing was correct. Run `apt update`
  before an upgrade.
- **The Nomad agent outlived an outage.** In the 2026-07-31 advertise
  incident this node's agent stayed up since 2026-04-26, dialing
  `10.88.0.1`, and its allocations kept rendering Vault templates while Nomad
  counted it down (U3 plan).

## If orangepi4a goes down

- Every bucket is gone: Loki and Tempo cannot flush to object storage,
  the registry cannot serve a blob, so embark cannot pull a model on its next
  start, OpenViking loses its blob store, and `backup-s3` fails.
- `s3.lab` (SeaweedFS), `openviking.lab` (ov-dash) and `mlflow.lab` stop
  answering. MLflow's runs and traces stay in Postgres on firebat, and its
  artifacts have the nightly GCS copy.
- `seaweedfs_data` is on this node only. The nightly backup copies the six
  durable buckets from SeaweedFS to GCS
  ([GCS backups](/components/gcs-backups.md)), so a restore loses at most a
  day. `loki` and `tempo` have no copy.

Related: [host volumes](/components/host-volumes.md),
[the host firewall](/components/host-firewall.md),
[the observability pipeline](/components/observability-pipeline.md).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `U1-upgrade-pin-hashistack-versions` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `U3-upgrade-nomad-2x` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `U4-upgrade-consul-2x` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
