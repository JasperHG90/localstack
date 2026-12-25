---
type: verdict
title: 'Verdict: cluster-maintainer-sandbox plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-sandbox: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T12:21:16+00:00'
slug: cluster-maintainer-sandbox
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The file and process limits are well supported by the two spikes. The network limit is not. The plan assumes all traffic goes through a proxy, but nothing it names makes a turned program use that proxy. It also does not say which kernels the limits need, although an existing node may be the target. Both can be fixed by revising the plan, so this is a fail and not a reject.

## Checked

- Read the plan, both spikes (outcome, output, run record, and the source of spike 1), and the plans or stubs of the split, local-run, deploy, orchestrator and write-limits tickets. The eval has no rows yet.
- Risk 1 is settled as worded, on arm64: files, new processes and a TCP port are refused on all threads in an unprivileged container. The spike's network result is about ports (8080 allowed, 8081 refused on the same host). It says nothing about hosts.
- Risk 2 is settled on arm64, with the published shared library. The static build was not tested, as the spike says.
- PR 23's code starts no other program, so blocking execve does not break it. Its HTTP clients all use Go's default transport, which reads proxy settings from the environment. That is a choice the program makes, not a limit on it.
- Grafeo's Go binding has `OpenWithOptions` with a `MemoryLimit`, so the memory fix is possible. PR 23 calls `Open`, so its graph code must change.
- go-landlock v0.11.2's own tests drop UDP rules below ABI 10.
- `.okf/nodes/placement.md` lists the Jetson and orangepi4a on Ubuntu jammy. The knowledge bundle records no kernel version for any node. That jammy's stock kernel is older than 6.7 is from my own knowledge, not measured here.
- I ran no containers and did not contact any node.

## Findings

- **p1**: nothing forces traffic through the proxy. The plan should choose how and list it as a risk. Two options:
  - Give the program no route out except the proxy, for example a container network without internet access. Then the run configuration is part of the sandbox, and both local-run and deploy must carry it.
  - Enforce it inside the image: open the A2A listener first, then deny all outgoing TCP and new internet sockets, and reach the proxy over a Unix socket in a shared folder. This fits "the sandbox is included in the build" better, and needs no Landlock network rule if seccomp blocks the sockets.
  Spike question: with the limits on, in the default unprivileged container, can a program still answer on its already open listener and reach an allowed host through the proxy, while a direct TCP dial to another host on the proxy's own port, a UDP send and a DNS lookup are all refused?
- **p2**: state the lowest kernel or Landlock ABI, and what happens below it. This depends on p1: a design without Landlock network rules could work on much older kernels. A read-only look at each candidate node (`uname -r`, `/sys/kernel/security/lsm`, the Landlock ABI) would settle it for existing nodes. It needs the operator's agreement if it means logging in to them.
- **p3**: add the proxy as its own outcome with its own touches, and add the memory change to O1's touches. If p1 needs run configuration too, consider making the proxy its own ticket after this one.

## Notes

- For the build, not a finding: Landlock rules attach to the file that exists when the rule is made. The programs reread their token files on every request because the tokens are rewritten. If a token is replaced by renaming a new file over it, a rule on the file stops matching, so allow the folder instead.
- With cgo, limiting all threads on a kernel below ABI 8 goes through libpsx. Spike 2 mentions an unrecorded run in which that killed the process until Landlock allowed listing `/proc/PID/task`.
