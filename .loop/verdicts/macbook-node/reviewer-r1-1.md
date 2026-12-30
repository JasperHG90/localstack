---
type: verdict
title: 'Verdict: macbook-node reviewer round 1'
description: 'reviewer verdict for round 1 of macbook-node: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T13:23:02+00:00'
slug: macbook-node
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The node works on the Mac as built, and the egress rules, the start order, the CLI fix and the decision record hold up. The role does not converge on a rerun after a version or agent change, and it can end green while the old program runs. That is f1 and f2, which block. The other three are plain text fixes.

## Checked

- **Gates:** `gate_stamp macbook-node` was green: pre_commit, cli_tests and r1 to r14, fingerprint f8b34c88. All ran without cache.
- **Rows r1 to r14:** I read each test against its `fails_when`. They render the real templates and assert the named values. None checks a rerun or an upgrade, and no row asks for that.
- **r15 (judgment): holds.** I read ADR 0078 against the three points. Context says macOS grants access per program and only in a login session. Risks says the pool stops accidents only, that whoever may submit a job may name it, and that a `raw_exec` job reads what the user reads. Risks also says root in the VM can remove the rules and reach the LAN and the Mac's loopback ports, but not the tokens in the job folders.
- **Egress, read on the Mac:** the loaded nftables table matches the template. `docker.service` has `Requires=` and `After=` on `sandbox-egress.service`, and both are active. In the script the rules load before docker.io is installed. I did not repeat the container port tests. Spikes 2 to 4 cover them.
- **State of the Mac:** both agents run, the VM's lima.yaml equals the rendered sandbox.yaml, sleep is 0, SleepDisabled is 1 and FileVault is off. I changed nothing.
- **Rerun:** I read every task for a second run, an upgrade, a rollback and a run that stops halfway. I ran `get_url` locally with a file that already has the right checksum and an unreachable URL, and it did not download. I did not run the role on the Mac.
- **Lima:** I read `loadOrCreateInstance` in v2.3.2 `cmd/limactl/start.go` and the default template.
- **CLI:** both callers pass the nodes through `judge_all`, which now counts by pool.
- **Privacy:** I searched the diff and the spikes for the operator's name, addresses and tokens. I found none.
- **Not checked:** a reboot with the rebuilt VM. The Mac had been up 27 minutes when I looked, and I did not establish whether that boot came after the rebuild.

## Findings

- **f1** (blocking): `launchctl print ... && exit 0` skips an agent that is loaded, whatever its plist now says. `launchctl kickstart -k` in the handler does not read a changed plist either. Reload the agent when its plist changed (bootout, wait until it is gone, bootstrap). It must come back to me because bootout returns before the agent has stopped, so a naive fix can fail.
- **f2** (blocking): `when: macos_node_nomad_archive.changed` ties the binary to the download, not to what is installed. From 2.1.1 to a newer version and back, the 2.1.1 zip is still in place, so the newer binary stays. The same condition on Lima leaves a broken folder after a stopped unpack. A handler notified before a later task fails is lost, and `ansible.cfg` does not force handlers, so the rerun sees an unchanged nomad.hcl and does not restart Nomad. Judge by the installed state, for example a folder per version, and restart Nomad in a way that survives a failed run.
- **f3**: make the comment point to the steps in `.okf/nodes/macbook.md`. The result fails closed, since that VM has no Docker socket, but it breaks the record's rule that the VM mounts no folder of the Mac.
- **f4**: also `docs/reference/monitoring.md:288` and `docs/how-to/ship-python-logs-to-openobserve.md:13`. Say that the Mac is not included.
- **f5**: drop the claim and the `autorestart 1` setting, or say on the node page that the Mac does not start by itself after its battery runs out.

## Notes

- `volumes { enabled = true }` lets a docker jobspec mount any path of the VM, its Docker socket included. Whoever submits jobs can already use `raw_exec` there, so this adds no new reach, but `hermes-on-macbook` should not mount VM paths.
- The agents' logs in `/opt/nomad/log` are not rotated.
