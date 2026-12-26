---
type: eval
title: 'Eval: cluster-maintainer-older-kernel'
description: 'Definition of done for cluster-maintainer-older-kernel: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:28:27+00:00'
slug: cluster-maintainer-older-kernel
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 524c9cabdfeb5798e09ce3e0c038e61dc68c9291f54ab1fc0ae9a13160179843
  at: '2026-12-26T21:28:27+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: inside each built image no direct connection leaves: TCP, UDP, a DNS lookup, and an open listener or accepted connection turned around with connect, with every address length below 16 bytes, or with MSG_FASTOPEN
  Fails when: any of those reaches another container, or a connect that is not refused by the filter succeeds
- r2: each image still answers on its listener and reaches only the listed hosts through its proxy, over the shorter socket path
  Fails when: the listener stops answering, a listed host is not reached, or a host or port off the list is reached
- r3: a program starts with Landlock ABI 3 and exits with an error naming the missing limit when Landlock is absent or older than ABI 3, or when its seccomp filter does not load
  Fails when: a program serves with fewer limits, or exits without naming what is missing
- r4: a proxy socket path too long for the filter is an error at the start that names the setting and the longest path allowed, and the filter's connect and bind rules are right in the interpreter
  Fails when: a path of 13 characters is accepted or one of 12 is refused, or the filter allows a connect of 16 bytes or more, refuses one of 15, or allows bind
- r5: the whole system still answers a question against the fakes with the new socket path
  Fails when: a local end-to-end test fails
- r6 (judgment): the attacks can be run on another machine's Docker with one command, the README says how, and they pass on the Orange Pi RV2 with the riscv64 images
  Fails when: the README lacks the command, or a run on the board shows a failed or skipped attack; the board is not reachable from every machine, so a reviewer checks it
- r7 (judgment): a draft decision replaces ADR 0070's Landlock ABI 4 rule and says what the filter now does and why; the README names Linux 6.2 or newer
  Fails when: a page still states that ABI 4 or Linux 6.7 is needed as current fact, or the accepted record was rewritten
- r8: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
