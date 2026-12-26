---
type: verdict
title: 'Verdict: cluster-maintainer-older-kernel plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-older-kernel: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-26T21:30:17+00:00'
slug: cluster-maintainer-older-kernel
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. For the sockets a program still has (a TCP listener, accepted TCP connections, Unix sockets), refusing `connect` at 16 bytes or more, together with the existing refusals of MSG_FASTOPEN, new internet sockets and io_uring, replaces Landlock's outgoing TCP rule. I found no other way for such a socket to reach another machine.

## Checked

Method: "ran" means I ran it unprivileged on this machine (Linux 7.2.12, arm64), without the filter. "Reasoned" means from knowledge of the kernel's code, not run. I ran nothing on the board.

- Short addresses. Ran the spike's `probe.py`: on a disconnected TCP listener, IPv4 needs 16 bytes and IPv6 needs 24; shorter is EINVAL, also for an IPv4 address on an IPv6 socket. The probe then stopped, because this kernel has no multipath TCP. The spike README reports the multipath result for the board. `server.Listen` turns multipath TCP off anyway.
- The length is a register value, so it cannot change after the filter reads it. Its low half is compared unsigned, so a negative length is refused too (reasoned).
- TCP_FASTOPEN_CONNECT. Ran: the option can be set, but it still needs a `connect` with a full address; a short one is EINVAL and a write is EPIPE.
- `sendto` with an address and no MSG_FASTOPEN. Ran: EPIPE.
- TCP_REPAIR. Ran: EPERM without privileges. Compose is the only deployment here, and the images run as nonroot.
- TCP_ULP (smc, tls, mptcp, espintcp). Ran: none available here, so this says little about the board. Reasoned: SMC passes the caller's address and length on to the TCP connect, so the same limit applies.
- `write`, `sendfile`, `splice` and aio carry no address or fast open flag (reasoned). io_uring is refused by the filter.
- Unix sockets. One that leads to another process, or passes a descriptor, needs a second socket or a hostile proxy. Landlock ABI 4 did not cover either, and ADR 0070 already forbids other Unix sockets in the container.
- `bind`: ABI 4 refused it for TCP, and the patch refuses it in the filter. No sandboxed program binds after its limits; the proxy, which does bind, is not sandboxed.
- Socket path: 2 + 12 + 1 = 15 bytes, so 12 characters is the right maximum. All three programs reach the proxy through `api.UseProxy`.
- Spike 1: read the README, stdout, run.json, script, patch and probe. All six test classes pass here and on the board, which settles the listed risk for the proxy path and for full-length connects.
- Facts against prose: problem, goal and outcomes match. ABI 3 is Linux 6.2.

## Findings

None.

## Notes

For the build; none of these could break the plan.

- The spike patch's `shortAddresses` proves nothing as written. It uses `listenerFD`, which is still listening. Ran: a listening socket answers EISCONN to 2, 15 and even 16 bytes, so the test would pass whatever the kernel accepted. Disconnect the socket before each attempt, and check without limits that a full-length connect works on it. Eval row r1 rests on this test. The short-address claim itself stands on `probe.py`, whose board output was not saved in the spike folder.
- `touches` is not the full list. The patch also needs `Dockerfile` (the `/sock` folder's owner), `internal/sandbox/peer/kernel.go` and `sandbox_test.go`, and the new decision record is a file too. The earlier sandbox plan was no more complete, and it does not change the split.
- The filter now carries this rule alone on every kernel, where Landlock also covered fast open before. The new record should say so.
- The comments on `minABI` and `LimitFiles`, and the "Linux 6.7" in both error messages, become wrong with this change.
