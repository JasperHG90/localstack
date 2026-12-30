---
type: verdict
title: 'Verdict: macbook-node reviewer round 2'
description: 'reviewer verdict for round 2 of macbook-node: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T13:35:00+00:00'
slug: macbook-node
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All five findings are fixed, and I found nothing the fixes broke. The role now judges by what is installed and what each agent was loaded with, so a stopped run or a version change is put right by the next run.

## Checked

- **Gates:** `gate_stamp macbook-node` was green on this tree: pre_commit, cli_tests and r1 to r14, fingerprint 61f58e07, no cache.
- **Code:** I read the changed tasks, defaults, plist template, new tests and doc passages, and walked through a run that stops at each step.
- **The Mac, read only:** both agents run with the new plists and `runs = 1`. The checksum of each agent's files equals its stamp, so another run would skip both. Nomad is v2.1.1, and Docker's default runtime is runsc.
- **Not checked:** I did not run the role, so changed=0 on the second run is the builder's report. An upgrade or rollback was tested only with fake archives. A reboot with the rebuilt VM and the new sandbox agent is still open.

## Findings

- **f1** resolved: the load task compares a checksum of the files with the stamp, boots the agent out, waits until it is gone, then bootstraps. If the agent does not stop in 90 seconds, bootstrap fails, the stamp stays old and the next run tries again. The test's fake launchctl refuses a bootstrap while the agent is loaded, so a fix without the wait would fail it.
- **f2** resolved: Nomad is unpacked when `nomad version` differs, which covers a rollback. Lima is unpacked beside its folder and swapped in. The Nomad binary and nomad.hcl are in the agent's watched files, so a restart is no longer lost.
- **f3** resolved: the comment points to macbook.md, and the agent starts Lima only when the VM's lima.yaml exists.
- **f4** resolved: the three passages name `hermes-macbook` as the exception.
- **f5** resolved: the setting and the claim are gone.

## Notes

- The plan's check for O1 asks for a test job run again after a reboot. The sandbox agent's command changed after spike 1, so the open reboot should confirm the VM comes back too.
- A stopped unpack can leave an `unpack.XXXXXX` folder in /opt/nomad. It does no harm.
- Delete the VM only after the bootout, as macbook.md says. With the agent loaded, it could start a VM that `limactl create` is still making.
