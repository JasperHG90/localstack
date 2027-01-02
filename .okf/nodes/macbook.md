---
type: node
title: hermes-macbook, the Mac for Hermes
description: "The MacBook (192.168.2.32) is an Intel Mac that runs Nomad as the logged-in user, so its jobs can use the Apple apps, and runs containers under gVisor in a Linux VM. Hermes and its runtime run here. It is alone in the node pool macbook, and a playbook of its own sets it up."
tags: [node, macbook, macos, gvisor, hermes]
status: stable
sources:
  - id: inventory
    resource: bootstrap/inventory/macbook.ini
  - id: playbook
    resource: bootstrap/playbooks/configure_macbook.yml
  - id: role
    resource: bootstrap/roles/macos_node
  - id: hermes-role
    resource: bootstrap/roles/macos_hermes
---

# hermes-macbook, the Mac for Hermes

The Mac runs [Hermes](/components/hermes.md) and its runtime, and the job that watches
the Mac. [ADR 0078](/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md)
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

`nl.orangecluster.hermes-pf` is a daemon that loads Hermes's firewall rules at boot. The
logs are in `/opt/nomad/log/`. Both were back 70 seconds after a reboot
(spike:macbook-node/1).

## Set it up

A person does this first, on the Mac:

1. Turn on Remote Login, and add the public key in `.ssh/id_rsa.pub` to the user's
   `~/.ssh/authorized_keys`.
2. Give the user `sudo` without a password.
3. Run `xcode-select --install`. Ansible uses the Python in Apple's command line tools.
4. Turn FileVault off and automatic login on. With FileVault on, nothing here starts after a
   reboot until someone logs in.

Then run `just macbook` in `bootstrap/`. It also lets Hermes's tunnel in on radxa.

Last, a person allows Hermes the Mac's apps, once:
[How to let Hermes use your Mac apps](../../docs/how-to/let-hermes-use-your-mac-apps.md).

## How it differs from the other nodes

- **It is not in `cluster.ini`.** The playbooks for `all` install apt packages and Podman.
- **`system` jobs skip it.** They run in the pool `default`. The job `macbook-observability` does
  here what `node-exporter`, `alloy` and `otel-hostmetrics` do on the other nodes. It runs
  natively, because a container would measure the VM. The alert `HermesDown` fires when a group
  of Hermes's jobs has not run for five minutes.
- **macOS has no `MemAvailable`.** Two recording rules in Prometheus
  (`deployments/infrastructure/services/prometheus/rules.yml`) make the Linux names, so the
  dashboards and alerts need no case for the Mac.
- **It has no Consul agent.** Nomad has the server's address, and no job here is in Consul.
- **Nomad prefers IPv4 here** (`preferred_address_family`). The Mac's IPv6 addresses can come
  first after a restart, and Hermes listens on IPv4 only. On 2026-12-31 its health checks failed
  for that reason, while Hermes itself worked.
- **It has the `docker` driver and no Podman.**
- **A container port needs the host network `loopback`.** The VM does not have the Mac's LAN
  address, so Docker cannot publish a port there.

## Traps

- **macOS refuses Calendar and Reminders without asking** when Nomad starts the program that
  wants them. The program has to start itself again with `responsibility_spawnattrs_setdisclaim`
  and carry its usage texts. macOS then asks once.
- **A container's `/secrets` and `/local` are empty.** Use a template with `env = true`.
- **A changed `sandbox.yaml` does not reach the VM.** To change its size, run
  `launchctl bootout gui/$(id -u)/nl.orangecluster.sandbox`, then
  `/opt/nomad/lima-2.3.2/bin/limactl edit --tty=false --cpus 12 --memory 20 --disk 200 sandbox`,
  then `just macbook`. That keeps its files. A disk can only grow. Deleting the VM rebuilds it, and deletes its
  Docker volumes too, `hermes_runtime_data` among them, which has the files of Hermes's
  shell. Copy that out first: `launchctl bootout gui/$(id -u)/nl.orangecluster.sandbox`, then
  `/opt/nomad/lima-2.3.2/bin/limactl delete --force sandbox`, then `just macbook`.
- **A changed firewall rule in `sandbox.yaml.j2` does not reach a VM that exists.** The
  provision script stops early there. Write the new `/etc/nftables.d/sandbox-egress.nft` in
  the VM and load it with `sudo nft -f /etc/nftables.d/sandbox-egress.nft`. Do not restart
  `sandbox-egress.service`: Docker depends on it and restarts too.
- **The job `hermes-ship-runtime` needs the Docker network `ship`.** A new VM has it. In a VM
  that exists, load the firewall rules first, as above, then run
  `docker network create --opt com.docker.network.bridge.name=ship0 ship`. A network without
  rules reaches the whole LAN.
- **The job `hermes-forage` needs the Docker network `forage`.** A new VM has it. In a VM that
  exists, do this before you deploy the job, and do not rebuild the VM for it. The order counts:
  on the network with the old rules, forage reaches both of Hermes's proxies
  (spike:hermes-forage/5).

  1. Write the new rules into the VM's file, from the root of this repository:

     ```shell
     sed -n '/^ *table inet sandbox_egress$/,/^ *EOF$/{s/^      //;/^EOF$/!p;}' \
       bootstrap/roles/macos_node/templates/sandbox.yaml.j2 |
       ssh -i .ssh/id_rsa localstack@192.168.2.32 /opt/nomad/lima-2.3.2/bin/limactl shell sandbox \
         sudo tee /etc/nftables.d/sandbox-egress.nft
     ```

  2. On the Mac, load them. The second command has to print the rules of `forage0`. When it prints
     nothing, stop: an empty file loads without an error.

     ```shell
     /opt/nomad/lima-2.3.2/bin/limactl shell sandbox sudo nft -f /etc/nftables.d/sandbox-egress.nft
     /opt/nomad/lima-2.3.2/bin/limactl shell sandbox sudo nft list table inet sandbox_egress | grep forage
     ```

  3. Make the network, and fetch the image, which can take longer than Nomad waits for it:

     ```shell
     /opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker network create --opt com.docker.network.bridge.name=forage0 forage
     /opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker pull ghcr.io/aldemaroc/forage@sha256:fbfa3ef909a02d288ff71f0043075d315502c59b701a26895a2d9e56c7319aa5
     ```

- **Scripts in Hermes's sandbox need the rule for port 3672, forage's.** A new VM has it. In a VM that
  exists, first push the image (`just rebuild` in `applications/hermes-runtime/`) and apply
  `deployments/applications`, which turns off what forage would show the sandbox
  ([ADR 0095](/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md)). The
  scripts must ask for the whole page by then, as [Hermes's page](/components/hermes.md) says. Then do
  steps 1 and 2 above, and check that the second command of step 2 with `grep 3672` instead prints a rule.
- **Apple's `rsync` stops halfway through a large copy to the Mac.** Two copies of Hermes's
  data hung at 6.4 GB, and rsync 3.5.3 finished the same copy.
- **Spotlight's indexing is off.** It kept the processor busy after the install, and the
  Mac hot.
- **A new VM needs its image.** Ubuntu removes a dated image after some months. Set a new address
  and checksum in the role's defaults then.
