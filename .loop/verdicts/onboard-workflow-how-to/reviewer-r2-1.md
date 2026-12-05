---
type: verdict
title: 'Verdict: onboard-workflow-how-to reviewer round 2'
description: 'reviewer verdict for round 2 of onboard-workflow-how-to: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T08:44:45+00:00'
slug: onboard-workflow-how-to
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Narrow round on f1. The fix is correct and touches nothing else, so the
ticket passes.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit pass, cli_tests pass,
  r1 pass, r2 pass, r4 pass, stamp green
  28e10fa5e87a83ee5e4210730e6a90b00d2fc57571e1d38e653bc824ab9a52de.
- Step 5 of the page: the `Vault refused role <key>` bullet now names only
  file name, branch and an unapplied role. A new first bullet says the
  Tailscale step fails with a 403 when the job is not in the `lab`
  Environment, and points at `environment: lab` and the repository's `lab`
  Environment.
- The new bullet against the sources: ADR 0031 line 46 says a job without
  `environment: lab` got a 403, and `.github/actions/lab-auth/action.yml`
  runs the Tailscale join before the Vault login step, so the order of
  failure the bullet implies holds. `docs/reference/github-actions.md`
  says the federated identity's subject requires the Environment.
- Step 4 of the page still sets `environment: lab`, so the bullet's pointer
  is to something the reader has. The Step headings and four H2 sections
  are unchanged (r1 still green).

## Findings

- f1: resolved at docs/how-to/request-lab-access-for-a-workflow-in-another-repository.md:93-98.
