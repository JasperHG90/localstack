---
type: eval
title: 'Eval: cluster-maintainer-local-run'
description: 'Definition of done for cluster-maintainer-local-run: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T12:29:40+00:00'
slug: cluster-maintainer-local-run
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: e4bde83ad9bc5739fa116cc292fdcd1eb0421edb3b7c024be4892e8f3a70d47d
  at: '2026-12-25T12:29:40+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: one command builds and starts the sandboxed images against the fakes with no credential of the operator's, and a question on the command line gets the diagnostician's answer
  Fails when: a real credential or outside host is needed, a sandbox limit is off, or no answer comes back
- r2: an update check against the fakes prints the title, body and changed files of each issue and pull request it would file
  Fails when: any of those is missing from the output, or the fake GitHub receives a write
- r3: the maintainer refuses another GitHub address than the real one unless DRY_RUN is set
  Fails when: it starts with another address and no DRY_RUN
- r4: live mode always sets DRY_RUN, uses the real GitHub address and keeps its memory folder apart from the fakes' one
  Fails when: the live configuration lacks DRY_RUN, holds a fake address, or shares the memory folder
- r5 (judgment): the README says how to run both modes, that live mode wants a read-only GitHub token and an OpenObserve login that cannot read traces, and that the riscv64 image is not tested here
  Fails when: one of those is missing or wrong
- r6: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
