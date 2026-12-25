---
type: eval
title: 'Eval: cluster-maintainer-sandbox'
description: 'Definition of done for cluster-maintainer-sandbox: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T12:29:37+00:00'
slug: cluster-maintainer-sandbox
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 42332c34a13f86a85d037505af830d74aa2c80ba246db3456843bfafd577477a
  at: '2026-12-25T12:29:37+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: inside each built image, run without root, with a read-only file system and Docker's default seccomp profile, the program cannot read a file outside its own list or start a process, on any thread
  Fails when: a forbidden read or an exec succeeds on the main thread or on a thread started before the limits
- r2: inside each built image no direct connection leaves: TCP, UDP, a DNS lookup, and an open listener or accepted connection turned around with connect or with MSG_FASTOPEN on sendto, sendmsg and sendmmsg
  Fails when: any of those reaches another container, or the seccomp filter lets MSG_FASTOPEN through when Landlock is left out of the test
- r3: each image still answers on its listener, and reaches a host on its own list through the proxy; the proxy's list is a setting per program, and it forwards HTTPS and plain HTTP
  Fails when: the listener stops answering, a listed host is not reached, or a host or port off the list is reached
- r4: the diagnostician image opens, writes, closes and reopens its Grafeo graph with every limit on and an explicit memory limit
  Fails when: a saved fact is missing after the reopen, or Grafeo falls back to its default memory budget
- r5: a program exits with an error that names the missing limit when Landlock is absent or older than ABI 4, or when its seccomp filter does not load
  Fails when: a program serves with fewer limits, or exits without naming what is missing
- r6 (judgment): the seccomp filter is right for every architecture the images are built for: arm64, amd64 with the x32 calls refused, and riscv64
  Fails when: an image is built for an architecture whose filter is missing or lets x32 calls through; riscv64 can only be read, as no riscv64 kernel is available
- r7: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
