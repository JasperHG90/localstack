---
type: eval
title: 'Eval: move-embark-to-applications'
description: 'Definition of done for move-embark-to-applications: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:46:48+00:00'
slug: move-embark-to-applications
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: efde12410d1358600e4a6dc2801591007402a548f075e619ebb6b2fba8fda5a3
  at: '2026-12-05T20:46:48+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: embark's code and build files live in applications/embark/, its tests (wherever they live) pass against the new paths, and every file Terraform reads stays in deployments/applications/services/
  Fails when: the tests or the justfile fail from the new folder, a moved file is still at the old path, or a file Terraform reads has moved
- r2: applications/embark/ has a README (what it is, its recipes, where it runs) and a justfile whose `show` recipe prints the image tag read from deployments/applications/services.tf, so its relative paths resolve
  Fails when: the README or justfile is missing, `show` is missing, or it prints an empty or non-ghcr.io tag
- r3: both Terraform roots still validate, so every file()/templatefile() path resolves
  Fails when: scripts/tf_validate.sh exits nonzero
- r4 (judgment): no reference outside heredocs and jobspecs points at a moved embark path; accepted decision records keep their text and get a dated Corrections line instead; no Nomad jobspec or heredoc text changed
  Fails when: git grep finds a stale services/embark/ path to a moved file outside heredocs, jobspecs and .loop/, an accepted record's body was rewritten, or a jobspec or heredoc changed
