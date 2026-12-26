---
type: node
title: radxa-dragon-q6a, the application node
description: "The Radxa Dragon Q6A (192.168.2.50) carries the application tier: Hermes, agentgateway, llm-guard, OpenViking, dash, registry-ui, ov-sync-consumer, Redis, NATS and both oauth2-proxy gates. Several jobs reach each other over loopback and so cannot move alone, six host volumes hold the rest in place, and its memory was down to 598 MB free by September 2026."
tags: [node, radxa-dragon-q6a, radxa, arm64, hermes, agentgateway, openviking, redis, nats]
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
  - id: infra-database
    resource: deployments/infrastructure/database.tf
  - id: hermes-jobspec
    resource: deployments/applications/services/hermes.hcl
  - id: openviking-jobspec
    resource: deployments/applications/services/openviking.hcl
  - id: redis-jobspec
    resource: deployments/infrastructure/services/redis.hcl
  - id: ov-dash-jobspec
    resource: deployments/applications/services/ov-dash.hcl
  - id: hermes-deployed
    resource: deployments/applications/services.tf
---

# radxa-dragon-q6a, the application node

radxa runs more jobs than the other four nodes together. Most of what a
person uses on the cluster, other than storage and monitoring, is here. The
cross-node picture is [node placement](/nodes/placement.md).

| Fact | Value | Source |
|---|---|---|
| Names | inventory `radxa` (also its Consul node name), Nomad `radxa-dragon-q6a`, SSH user `radxa` | `bootstrap/inventory/cluster.ini` |
| Address | `192.168.2.50` | same |
| Board | Radxa Dragon Q6A (from the hostname) | |
| OS and arch | Ubuntu noble, arm64 | U1 plan |
| CPU, RAM | 8 CPUs. 5.4 GiB available on 2026-08-22, 598 MB free by 2026-09-09. Total not recorded | SY1 plan review, `ov-dash.hcl` header |
| Nomad | client, pool `default`, no node class, worker reservation | [placement](/nodes/placement.md) |
| Tailnet | not on it, `tailscaled` stopped | `bootstrap/playbooks/configure_tailscale.yml` |

## What runs here

Pinned by `value = "radxa-dragon-q6a"`, either literal in the jobspec or a
`*_hostname` value in `deployments/applications/services.tf`.

| Job | Ports | Why here |
|---|---|---|
| `hermes-runtime` (6000 MHz, 896 MB reserved and 3072 MB cap) | 2222, from this node only | Where Hermes's commands run, under gVisor. This node has the second Podman socket it needs. See [Hermes](/components/hermes.md#the-runtime). |
| `hermes` (five tasks, 2000 MHz and 1536 MB for the gateway) | 8642, 9119, sidecars 1934 (open to the runtime's bridge) and 8093 on loopback | Deployed here in `669435d`. It stays with OpenViking, which it reaches on `192.168.2.50:1933` over `lo`. See [Hermes](/components/hermes.md). |
| `agentgateway` (400 MHz and 512 MB, plus a 32 MB `model-sync` sidecar) | 8090, 8091, 8092 | The operator's choice, in the room Bifrost left. The Jetson is kept for embark. See [agentgateway](/components/agentgateway.md). |
| `llm-guard` (100 MHz and 56 MB with its sidecar, 160 MB cap) | 8096, sidecar 8095, both on loopback | agentgateway calls it on loopback. See [llm-guard](/components/llm-guard.md). |
| `openviking` (5000 MHz, 1536 MB) | 1933, sidecar 8094 on loopback | It was put beside Bifrost. Its calls now go through the edge, so the gateway does not tie it here. See [the OpenViking service](/components/openviking-service.md). |
| `dash` (two tasks) | 8000, 8001 | Next to `oauth2-proxy`, which reaches it at `127.0.0.1:8000` and `:8001`. See [dash](/components/dash.md). |
| `registry-ui` (two tasks) | 8002, 8003 | Next to `oauth2-proxy-registry-ui`, same loopback shape. See [registry-ui](/components/registry-ui.md). |
| `oauth2-proxy`, `oauth2-proxy-registry-ui` (200 MHz, 128 MB each) | 4180, 4181 | firebat had about 100 MHz left when L1 placed the first one ([the edge proxy](/components/edge-proxy.md)). |
| `ov-sync-consumer` (200 MHz, 128 MB) | none | Beside NATS and OpenViking, the two services it calls. See [ov-sync-consumer](/components/ov-sync-consumer.md). |
| `redis` (500 MHz, 512 MB) | 6379 | No reason recorded. See [Redis](/components/redis.md). |
| `nats` with its exporter | 4222, 8222, 7777 | Built here instead of on the planned RISC-V board ([proposal](/proposals/riscv-worker-node.md)). See [NATS](/components/nats.md). |

The system jobs `node-exporter`, `alloy` and `otel-hostmetrics` run here too.

Host volumes: `hermes_data` (1 to 5 GiB), `hermes_runtime_data` (1 to 20 GiB), `openviking_data_v2` and the unused
`openviking_data` (1 to 10 GiB each),
`driftwatch_data` (unused) and `registry_ui_data` (100 MiB to 1 GiB each), `nats_data`
(2 to 20 GiB).

## Firewall rules that name this node

| Rule | Where |
|---|---|
| Worker base ports from `192.168.0.0/16` | `bootstrap/playbooks/configure_network.yml` |
| `node_exporter_radxa` 9100 from `.47`, `redis` 6379 from `.46` and `.30` (not enforced: Podman DNAT, see [Redis](/components/redis.md)), `nats` 4222 and 8222 from the LAN and 7777 from `.47`, `oauth2_proxy` 4180 and 4181 from `.30` | `deployments/infrastructure/services.tf` |
| `hermes` 8642 and 9119 from `.30`, `agentgateway` 8090 from `.30` and 8091 from `.47`, `dash` 8000 from `.50`, `openviking` 1933 from `.50`, `.30`, `.47` and `.29` | `deployments/applications/services.tf` |
| Still live until someone deletes them: 8080 from the LAN (Bifrost), 8010 from `.50` and `.47` (driftwatch) | nothing, rules only add |

As a caller, `192.168.2.50` is admitted by embark (8000) on the Jetson, for
agentgateway, by the Mac's LLM server, and by OpenObserve on orangepi4a.

Vault on firebat also has to reach Redis here, at `192.168.2.50:6379` from
`deployments/infrastructure/database.tf`. The `redis` entry lists `.30` for
that, but ufw does not filter 6379, so nothing blocks it either way.

## What dials it by literal address

`local.agentgateway_host`. HAProxy's `agentgateway`, `dash`, `registryui`, `ovapi` and `hermesgw` backends.
Prometheus's scrape targets.
embark's `redis_host`. The NATS exporter. Vault's Redis connection. ov-dash's
`openviking_host`. The `*_host` values beside each `*_hostname` in
`deployments/applications/services.tf`.

## Quirks and traps

- **A relabeled repository stops `apt update`.** On 2026-12-17 Radxa's `noble`
  repository had changed its `Origin` and `Label`. Radxa's own key had signed
  it, so one `apt-get update` with `--allow-releaseinfo-change-origin
  --allow-releaseinfo-change-label` accepted it. Before accepting another one,
  check the repository's `InRelease` file with `gpgv --keyring
  /usr/share/keyrings/radxa-archive-keyring.gpg`.
- **A package upgrade touches the boot firmware.** It would replace Radxa's
  `edk2-radxa-dragon-q6a` and `radxa-firmware`. `install_dependencies.yml`
  upgrades every package and can reboot the node, so run it here with
  `--tags hashicorp_key` when only the HashiCorp key is stale.
- **Restarting Nomad can restart jobs.** The restart on 2026-12-17 replaced
  agentgateway and one `backend` container with
  `failed to start logmon`. The other 20 containers kept running.
- **Loopback pairs move together.** agentgateway with llm-guard, dash with `oauth2-proxy` and registry-ui
  with `oauth2-proxy-registry-ui` dial `127.0.0.1`. The two proxies are in the infrastructure root and their
  upstreams are literals there, so moving either half breaks the pair with no
  plan error.
- **Volumes hold the node full.** `openviking_data_v2` and `hermes_data` are
  single-node-writer, so their jobs cannot move to make room. ov-dash went to
  [orangepi4a](/nodes/orangepi4a.md) for that reason.
- **Nomad has about 10 MB left to reserve here** since llm-guard came on
  2026-12-21, while 3.8 GB was free. A job that asks for more waits forever, and
  its `terraform apply` hangs with it. Lower a reservation first, or set a small
  `memory` with a `memory_max`.
- **The memory sum is read off jobspecs.** `redis.hcl` puts reservations at
  about 6.7 GB steady, and says it was never measured on the node. Its extra
  1.3 GB for the nightly backups no longer applies: they moved to ubuntu on
  2026-12-14. Confirm with `free -m` before raising anything.
- **Redis loses its users on restart.** Vault-minted ACL users live only in
  memory, so any restart of the Redis task (a node reboot included) leaves
  consumers such as embark serving uncached until they are restarted by hand.
- **DNS falls back past the router.** NetworkManager writes
  `/etc/resolv.conf` here, not a `127.0.0.53` stub. `configure_dns.yml` adds
  `1.1.1.1` and `9.9.9.9` after the router and keeps `search home`
  ([ADR 0033](/decisions/0033-networkmanager-nodes-get-public-fallback-resolvers.md)).
  A container keeps the copy made when it was created, so restart
  host-network jobs after changing it.
- **Stale apt cache.** U4 found this node still offering Consul `1.22.6-1`
  as its candidate. Run `apt update` before an upgrade.

## If radxa-dragon-q6a goes down

- Hermes, agentgateway and OpenViking stop, so no agent, no model call from
  anywhere, CI and OpenObserve's judges included, and no context store.
  `openviking.lab` (ov-dash on orangepi4a)
  loads but cannot search.
- `dash.lab`, `registry-ui.lab`, `agentgateway.lab`, `openviking-api.lab` and
  `hermes-gateway.lab` stop answering.
- embark loses its Redis cache. NATS and ov-sync-consumer stop, so repo
  docs and local ovsq syncs stop reaching OpenViking until it is back. The
  OV_SYNC stream keeps the events on disk.

Related: [host volumes](/components/host-volumes.md),
[the host firewall](/components/host-firewall.md),
[Vault's dynamic secrets engines](/components/vault-secrets-engines.md).

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- `.loop/verdicts/SY1-switchyard-deployment.plan-validator.snapshot.md` as of commit `3ec5d1e`, since deleted
- loop ticket `U1-upgrade-pin-hashistack-versions` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `U4-upgrade-consul-2x` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
