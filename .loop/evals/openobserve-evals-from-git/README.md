---
type: eval
title: 'Eval: openobserve-evals-from-git'
description: 'Definition of done for openobserve-evals-from-git: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:22:40+00:00'
slug: openobserve-evals-from-git
signoff:
  signer: delegated:jasperginn@gmail.com/claude-main
  hash: 36699d1c2f8439eeadb0b6ac3471595c16d578287fc6c29b1224fea9b1ceb159
  at: '2026-12-14T13:22:40+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the score config, scorer, eval job and dataset for viking_search are files under deployments/applications/openobserve/evals/, and every cross-reference (scorer to score config and provider, job to scorers and inputMapping keys) is a name, not an id
  Fails when: a kind has no file, a file does not parse, a reference names something no file or known provider defines, or any file holds a numeric OpenObserve id
- r2: run against a fake API, the push POSTs every object into an empty store with names resolved to ids, adopts existing objects by name, activates a job that is not active, and on a second run with unchanged files sends no PUT, no POST and no activate
  Fails when: an object is missing after the first run, a body carries a name where an id belongs, an existing job name is POSTed again, an active job gets an activate call, or the second run sends any write
- r3: the push checks every file before its first write and refuses a filter operator outside =, !=, contains, not_contains, or a name it cannot resolve
  Fails when: a file with an unknown operator or an unresolved name causes any write to the fake API, or the script exits 0
- r4: terraform_data.openobserve_evals runs the push on every apply of the applications root, after terraform_data.openobserve_providers
  Fails when: the resource is missing, does not re-run when an evals file changes, or its depends_on does not name terraform_data.openobserve_providers
- r5: the evals README documents each kind's file format, name references, what the push does on apply (including re-activating a paused job) and the operator allow-list
  Fails when: the README is missing, omits one of the four kinds, misses an allowed operator, or does not mention a top-level key the example files use
- r6: repo hooks, the CLI suite and the knowledge check pass, with the component page and how-to updated
  Fails when: just pre_commit, the CLI test suite or kmctl check fails
- r7 (judgment): after an apply of the applications root, the live viking_search_hit score config, scorer, eval job and dataset keep their entityIds (adopted, not duplicated), the job stays active, and a second apply leaves every version unchanged
  Fails when: a duplicate object appears, an entityId changes, the job is not active, or a version bumps on the second apply
