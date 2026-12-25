---
type: eval
title: 'Eval: cluster-maintainer-split'
description: 'Definition of done for cluster-maintainer-split: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T12:20:48+00:00'
slug: cluster-maintainer-split
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 47d05c30d6f62b5e1eb27eb22dbf6f009a7b0a055e589c2e09f50003db0c0212
  at: '2026-12-25T12:20:48+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the diagnostician starts from its own settings and refuses to start when a GitHub token file is also configured
  Fails when: the diagnostician needs a GitHub setting to start, or starts with GITHUB_TOKEN_FILE set
- r2: the maintainer starts from its own settings and refuses to start when an OpenObserve login, a Nomad token or the memory folder is also configured
  Fails when: the maintainer needs one of those settings to start, or starts with OPENOBSERVE_LOGIN_FILE, NOMAD_TOKEN_FILE or MEMORY_DIR set
- r3: the maintainer offers the model exactly eight tools: list_updates, release_notes, list_work, repo_search, repo_read, open_update_pr, open_change_pr and file_issue
  Fails when: ask_hermes, notify_operator or any other tool is offered, or one of the eight is missing
- r4: the diagnostician and maintainer programs do not import each other's packages, and the maintainer holds no code that calls Hermes
  Fails when: go list shows either program depending on the other's package, or the maintainer's code, prompt or settings can send a message to Hermes
- r5: Hermes reaches the diagnostician and is refused by the maintainer, even when the maintainer's callers file lists it
  Fails when: a hermes token listed in both callers files gets anything but 401 or 403 from the maintainer, or is refused by the diagnostician
- r6 (judgment): the tests of pull request 23 that still apply are carried over, including the two Grafeo memory tests, which a just recipe runs
  Fails when: a test from the pull request is dropped or weakened for a reason other than the removal of Hermes or the split, or no recipe runs the Grafeo tests
- r8: the maintainer refuses to propose an edit to any file under applications/cluster-maintainer/
  Fails when: open_change_pr accepts such a path, or sends anything to GitHub for it
- r7: the repository's gates pass, with a pre-commit hook that runs gofmt, go vet and the Go tests of the new module
  Fails when: the hook is missing or fails, or pre-commit, the CLI tests or kmctl check fails
