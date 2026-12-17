---
description: "Undo the split between Hermes and its runtime, first live and then in Terraform."
stale_after: 2027-03-17
sources:
  - resource: deployments/applications/services/hermes-runtime.hcl
  - resource: deployments/applications/services/hermes.hcl
---

# How to put Hermes's shell back inside Hermes

## Introduction

Hermes runs the model's commands in a second job, `hermes-runtime`. These steps
return to the single job from before, where the shell runs beside Hermes. Use
them when the split breaks something you need now. Steps 1 and 2 take about
three minutes, and Hermes is down for most of that.

## Prerequisites

- The `localstack` CLI, signed in: `localstack whoami` shows a Vault session.
- SSH to radxa with the repository's `.ssh/id_rsa`.
- The `pre-split` tag on the `hermes` job, which keeps the last version from
  before the split. `nomad job history hermes` shows it.

## Directions

### Step 1: Stop the runtime

Hermes needs the runtime's memory back before it can start.

```bash
eval "$(localstack env)"
nomad job stop hermes-runtime
```

The last line reads `finished with status "complete"`.

### Step 2: Return Hermes to the old version

```bash
nomad job revert hermes pre-split
```

The command ends with `Deployment completed successfully`. This brings back the
old image, `config.yaml`, prompts and memory size together.

### Step 3: Copy back what changed since the split

Skills keep their state in the runtime's volume now, so Hermes's own copy is
old. Print both folders on radxa, then copy `state` and `newspaper`:

```bash
ssh -i .ssh/id_rsa radxa@192.168.2.50
sudo sh -c 'ls -d /opt/nomad/data/host_volumes/*/newspaper'
sudo cp -a <runtime volume>/state <runtime volume>/newspaper <hermes volume>/
```

The Hermes volume is the one that also holds `config.yaml`.

### Step 4: Undo the change in Terraform

Until you do, the next apply brings the split back. Revert the commit that
added `nomad_job.hermes_runtime`, then apply:

```bash
git revert <commit>
cd deployments/applications && just apply
```

The plan changes `nomad_job.hermes` and destroys `nomad_job.hermes_runtime`.
The volume is in the commit before it. Leave that one alone: reverting it and
applying the infrastructure root deletes `hermes_runtime_data` and its files.

### Step 5: Remove the gVisor socket from the node

This step is optional, because nothing uses the socket once the runtime is
gone. Restarting Nomad can restart other jobs on radxa.

```bash
ssh -i .ssh/id_rsa radxa@192.168.2.50
sudo rm /etc/nomad.d/sandbox.hcl
sudo systemctl restart nomad
sudo systemctl disable --now podman-gvisor.socket podman-gvisor.service sandbox-egress.service
```

`localstack status` shows every node ready and every job healthy.

## Additional resources

- [How to save something to OpenViking through Hermes](save-something-to-openviking-through-hermes.md)
