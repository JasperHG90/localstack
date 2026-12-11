---
type: node
title: jetson-orin-nano, the GPU node
description: "The Jetson Orin Nano (192.168.2.46) is the only GPU, and it serves embark's embedding and rerank models from 7619 MB of memory the GPU and the OS share. Root Podman runs the NVIDIA runtime, the CUDA libraries are bind-mounted by path, and losing it stops every embedding in the cluster."
tags: [node, jetson-orin-nano, jetson, gpu, cuda, arm64, embark]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: inventory
    resource: bootstrap/inventory/cluster.ini
  - id: configure-nvidia-ctk
    resource: bootstrap/playbooks/configure_nvidia_ctk.yml
  - id: embark-jobspec
    resource: deployments/applications/services/embark.hcl
  - id: embark-readme
    resource: applications/embark/README.md
  - id: apps-services
    resource: deployments/applications/services.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: haproxy-jobspec
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: embark-deployed
    resource: deployments/applications/services/embark.hcl
  - id: embark-memory
    resource: deployments/applications/services/embark.hcl
  - id: openobserve-agent-jobspec
    resource: deployments/applications/services/openobserve-agent.hcl
---

# jetson-orin-nano, the GPU node

The Jetson is the one node with a GPU, and it runs three service jobs, embark,
otel-postgres and openobserve-agent, and one periodic batch job,
openobserve-watcher.
The cross-node picture is [node placement](/nodes/placement.md).

| Fact | Value | Source |
|---|---|---|
| Names | inventory `jetson_nano` (also its Consul node name), Nomad `jetson-orin-nano`, SSH user `localstack` | `bootstrap/inventory/cluster.ini` |
| Address | `192.168.2.46` | same |
| Board | NVIDIA Jetson Orin Nano, firmware above 36.0 | [flashing notes](/practices/jetson-orin-nano-flashing.md) |
| OS and arch | Ubuntu jammy, arm64, like orangepi4a. The other three run noble | U1 and U4 plans |
| CPU, RAM | 6 CPUs, 7619 MB unified memory with no separate VRAM | SY1 plan review (2026-08-22), `embark.hcl` |
| CUDA | libraries at `/usr/local/cuda-12.6/lib64`, cuDNN 9 under `/usr/lib/aarch64-linux-gnu` | `embark.hcl` bind mounts |
| Storage | not recorded. The flashing notes link guides for moving to NVMe after SD card setup, without saying it was done | [flashing notes](/practices/jetson-orin-nano-flashing.md) |
| Nomad | client, pool `default`, no node class, worker reservation | [placement](/nodes/placement.md) |
| Tailnet | not on it, `tailscaled` stopped | `bootstrap/playbooks/configure_tailscale.yml` |

## GPU setup

`bootstrap/playbooks/configure_nvidia_ctk.yml` targets this host alone. It
deletes the broken OCI hook
`/usr/share/containers/oci/hooks.d/oci-nvidia-hook.json`, makes
`nvidia-container-runtime` root Podman's default runtime in
`/etc/containers/containers.conf` (root, because the Nomad Podman driver runs
as root), and sets `no-cgroups = true`, which Jetson/Tegra requires.

The runtime injects the driver but not the toolkit. A job that wants the GPU
needs three things, all measured on this node (`embark.hcl`, commit
`db51630`, and `applications/embark/README.md`):

1. `NVIDIA_VISIBLE_DEVICES=all` and
   `NVIDIA_DRIVER_CAPABILITIES=compute,utility`.
   Without them there is no `libcuda.so.1` and no `/dev/nvhost-*`, and
   onnxruntime falls back to CPU with the health check green.
2. Nine bind mounts, `/usr/local/cuda-12.6/lib64` and eight cuDNN libraries,
   plus `LD_LIBRARY_PATH=/usr/local/cuda/lib64`.
3. `security_opt = ["seccomp=unconfined", "label=disable"]`, because seccomp
   blocks the GPU ioctls on `/dev/nvhost-*` and `/dev/nvmap`.

The mounts name `cuda-12.6`, so a JetPack upgrade that moves the toolkit
breaks embark.

## What runs here

| Job | Why here |
|---|---|
| `embark` (prestart 200 MHz and 256 MB, server 4000 MHz and 5632 MB), port 8000 | Built for this GPU: `embark_hostname = "jetson-orin-nano"`, "embark is built for the Orin Nano's GPU" (`deployments/applications/services.tf`). Its image, `embark-jetson`, is built and pushed by hand. See [embark](/components/embark.md). |
| `openobserve-agent` (1000 MHz and 990 MB), port 8004 | The o2-ai agent behind OpenObserve's AI assistant. It peaked at 894 MiB under its 990 MiB limit. orangepi4a beside OpenObserve has 40 MB unallocated and firebat has no unallocated CPU, while this node had 1027 MB and 5268 MHz after otel-postgres (spike:openobserve-bifrost-llm/9). It leaves about 37 MB of Nomad memory unallocated, enough for the watcher's 32 MB. See [OpenObserve](/components/openobserve.md#the-ai-assistant). |
| `openobserve-watcher` (50 MHz and 32 MB, every five minutes) | Checks OpenObserve on orangepi4a from outside it. jetson had the most free memory among the nodes that do not run OpenObserve (spike:openobserve-watcher/1). See [OpenObserve](/components/openobserve.md#what-watches-openobserve). |
| `otel-postgres` (100 MHz and 128 MB) | Scrapes firebat's Postgres for OpenObserve's Infra > Databases page. firebat's CPU is fully reserved, and on 2026-12-11 jetson had the most unallocated memory of the other nodes (1155 MB). See [OpenObserve](/components/openobserve.md#the-databases-page). |

The system jobs `node-exporter` and `alloy` run here too.

Host volumes: `embark_data` (5 to 50 GiB, ModelKits that can be pulled again
at the cost of a slow start) and `openobserve_watcher_state` (the watcher's
last result).

## Firewall rules that name this node

| Rule | Where |
|---|---|
| Worker base ports from `192.168.0.0/16` | `bootstrap/playbooks/configure_network.yml` |
| `node_exporter_jetson` 9100 from `.47` | `deployments/infrastructure/services.tf` |
| `embark` 8000 from `.50` (Bifrost, driftwatch), `.46` (its own Consul check) and `.47` (Prometheus) | `deployments/applications/services.tf` |
| `openobserve_agent` 8004 from `.29` (OpenObserve) and `.46` (its own Consul check) | `deployments/applications/services.tf` |
| Still live, no longer declared, checked on the node 2026-11-24: 6006 and 4317 from the LAN, 8100 from `.47`. Nothing listens on them. An old LAN-wide 8000 rule is gone | `ufw status` on the node |

As a caller, `192.168.2.46` is admitted by Redis (6379) on radxa for embark's
cache, and by Loki and Tempo on ubuntu. An older rule for hermes 8642 on
radxa, from a retired caller here, left Terraform in ticket `docs-refresh`.
Firewall rules only add, so it stays on radxa until someone runs `sudo ufw
delete allow from 192.168.2.46 to any port 8642 proto tcp` there.

## What dials it by literal address

`embark_host` for Bifrost, `embark_url` for driftwatch, the embark firewall
entry, and Prometheus's scrape targets, all `192.168.2.46`.

## Quirks and traps

- **Memory is shared with the GPU.** Every CUDA allocation is charged to the
  task's cgroup. `NvMapMemAllocInternalTagged ... error 12` is the GPU
  allocator hitting that limit. embark's `memory = 5632` leaves about 967 MB
  for a host baseline measured at about 1019 MB. 6144 would move the failure
  to the host OOM killer (commit `528ef7f`).
- **`memory_max` is not headroom.** Oversubscription is off at the server,
  so the cgroup is set from `memory` alone. This was measured here, with
  `memory=4096/memory_max=5120` producing a 4096 MiB cgroup, and every other
  jobspec that cites the finding points at `embark.hcl`.
- **Reservations did not match the box.** On 2026-08-22, with a second,
  6.5 GB job still here, the node had 389 MiB available of 7.4 GiB (SY1 plan
  review). Check `free -m` before trusting Nomad's numbers on this host.
- **Snap hold.** The flashing notes link an NVIDIA forum fix for snaps
  breaking after an update
  ([flashing notes](/practices/jetson-orin-nano-flashing.md)).

## If jetson-orin-nano goes down

- No embeddings or reranking anywhere. Bifrost's `embark/*` models fail,
  OpenViking's readiness check answers 503, and its search stops.
- driftwatch cannot score, since it dials embark directly.
- Nothing else can take the work: no other node has a GPU, and embark's
  config asks for CUDA alone.

Related: [host volumes](/components/host-volumes.md),
[Bifrost](/components/bifrost.md),
[driftwatch](/components/driftwatch.md),
[Redis](/components/redis.md).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- `.loop/verdicts/SY1-switchyard-deployment.plan-validator.snapshot.md` as of commit `3ec5d1e`, since deleted
- loop ticket `U1-upgrade-pin-hashistack-versions` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
