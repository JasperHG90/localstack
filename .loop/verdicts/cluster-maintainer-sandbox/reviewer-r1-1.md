---
type: verdict
title: 'Verdict: cluster-maintainer-sandbox reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-sandbox: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T19:57:27+00:00'
slug: cluster-maintainer-sandbox
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The sandbox holds. I found no way to read a forbidden file, run a program, or reach a host off the list in the images as the tests start them. All gates and eval rows are green on my own stamp. One documentation finding: the claim that the proxy is the only way out is true only while no other Unix socket is mounted. Its fix need not come back to me.

## Checked

- **Gates.** I ran `gate_stamp`: green, fingerprint 3c5e6fb2. That covers pre_commit, cli_tests, r1 to r5 and r7, none of them cached.
- **Code read.** All of the changed Go, the Dockerfile, justfile, `images_test.py`, README and ADR 0070, plus the go-landlock 0.11.2 and psx 1.2.78 source that applies the limits.
- **Before the limits.** Only settings, the listener and the transport swap come first. No connection is accepted until `Serve`, after the limits. Grafeo opens after them.
- **r1.** Each attack must first succeed without limits, then fail with a permission error, on 8 old threads and the main one. It uses the program's own `limit`.
- **r2.** Same shape for the reused listener and accepted connection. The seccomp and Landlock halves are each tested alone for MSG_FASTOPEN, with different expected errors.
- **r3.** Refusals must be the proxy's own 403. The real programs run too, and every thread must have two seccomp filters.
- **r4, r5.** r4 reads the limit back from Grafeo and reopens the graph. r5 runs the real programs, `maintainer check` included, and matches the message.
- **r6 (judgment): holds.** I read the filter's jumps and argument offsets, and ran its test built for arm64, amd64 and riscv64, the last two emulated. A foreign architecture is killed, x32 numbers are killed on amd64, and call numbers come from x/sys per architecture. All nine deployable images exist with the right architecture and user 65532. No riscv64 or amd64 kernel has loaded the filter.
- **Older kernels.** go-landlock uses other code (libpsx) below ABI 8, which this kernel never reaches, and spike 2 once saw libpsx kill the process. I answered the version call with 4 and then 7 and reran the r1 to r4 attacks and the real programs in the built images. The limits held and the programs served. The library's workaround lets a cgo program list its own `/proc/PID/task`, which is harmless.
- **Proxy.** I sent 13 raw requests: a misleading Host header, userinfo in the URL, `//host`, CONNECT with a path or full URL, an upgrade, an HTTP/2 preface. None reached the unlisted server.
- **`just grafeo` and `just test-board`.** Not rerun by the implementer after the change, so I ran both in a copy. Both pass.

## Findings

**f1** (docs, not blocking). After `limit()` in the maintainer image, a test of mine connected to `/tmp/x/s.sock`, a folder outside the list, and read an answer from it. The design depends on this: the proxy's socket has no Landlock rule either. README line 46 says the program "reaches the outside only through `proxy`", and ADR 0070 says the same. "Know before you change it" covers only the proxy's folder. This matters for the deploy ticket: from memory, not checked here, Nomad puts its Task API socket (`api.sock`) in each task's secrets folder. Say in the README and the ADR that no other Unix socket may be mounted, or that each one is a way out.

## Notes

- `SetMultipathTCP(false)` is not tested, since spike 3 found no MPTCP in this kernel. Check it on a node that has it.
- `stat` and `chmod` still work on files outside the list, within normal file permissions. Contents stay unreadable.
- The proxy closes a tunnel once either side stops sending, so a client that half-closes loses the answer. Normal HTTPS clients do not do that.
- The riscv64 Grafeo source is pinned by tag, while the other two are pinned by checksum.
