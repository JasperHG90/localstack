---
type: node
title: hermes-macbook, the Mac for Hermes
description: "The MacBook (192.168.2.32) is an Intel Mac that runs Nomad as the logged-in user, so its jobs can use the Apple apps, and runs containers under gVisor in a Linux VM. It is alone in the node pool macbook, and a playbook of its own sets it up."
tags: [node, macbook, macos, gvisor, hermes]
status: stable
sources:
  - id: inventory
    resource: bootstrap/inventory/macbook.ini
  - id: playbook
    resource: bootstrap/playbooks/configure_macbook.yml
  - id: role
    resource: bootstrap/roles/macos_node
---

# hermes-macbook, the Mac for Hermes

The Mac is a node for [Hermes](/components/hermes.md), which still runs on radxa. [ADR
0078](/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md)
says why it is one node, and what that costs.

| Fact | Value | Source |
|---|---|---|
| Names | inventory `hermes_macbook`, Nomad node `hermes-macbook`, SSH user `localstack` | `bootstrap/inventory/macbook.ini` |
| Address | `192.168.2.32` | same |
| Hardware | MacBook Pro 16-inch 2019, 8-core Intel i9, 32 GB, 466 GB disk | read on the Mac, 2026-12-30 |
| OS | macOS 26.7 | same |
| Node pool | `macbook` | `macos_node_pool` in the role |

## What runs here

| Login agent | What it runs |
|---|---|
| `nl.orangecluster.nomad` | the Nomad client, as `localstack` |
| `nl.orangecluster.sandbox` | Lima, with the VM `sandbox`: Docker, whose default runtime is gVisor |

Their logs are in `/opt/nomad/log/`. Both were back 70 seconds after a reboot
(spike:macbook-node/1).

## Set it up

A person does this first, on the Mac:

1. Turn on Remote Login, and add the public key in `.ssh/id_rsa.pub` to the user's
   `~/.ssh/authorized_keys`.
2. Give the user `sudo` without a password.
3. Run `xcode-select --install`. Ansible uses the Python in Apple's command line tools.
4. Turn FileVault off and automatic login on. With FileVault on, nothing here starts after a
   reboot until someone logs in.

Then run `just macbook` in `bootstrap/`.

## How it differs from the other nodes

- **It is not in `cluster.ini`.** The playbooks for `all` install apt packages and Podman.
- **`system` jobs skip it.** They run in the pool `default`, so nothing watches the Mac yet.
- **It has no Consul agent.** Nomad has the server's address, and no job here is in Consul.
- **It has the `docker` driver and no Podman.**
- **A container port needs the host network `loopback`.** The VM does not have the Mac's LAN
  address, so Docker cannot publish a port there.

## Traps

- **macOS refuses Calendar and Reminders without asking** when Nomad starts the program that
  wants them. The program has to start itself again with `responsibility_spawnattrs_setdisclaim`
  and carry its usage texts. macOS then asks once.
- **A container's `/secrets` and `/local` are empty.** Use a template with `env = true`.
- **A changed `sandbox.yaml` does not reach the VM.** Deleting the VM rebuilds it, and deletes its
  Docker volumes too: `launchctl bootout gui/$(id -u)/nl.orangecluster.sandbox`, then
  `/opt/nomad/lima-2.3.2/bin/limactl delete --force sandbox`, then `just macbook`.
- **A new VM needs its image.** Ubuntu removes a dated image after some months. Set a new address
  and checksum in the role's defaults then.
