---
type: verdict
title: 'Verdict: push-proxy-branch-list reviewer round 1'
description: 'reviewer verdict for round 1 of push-proxy-branch-list: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T14:26:39+00:00'
slug: push-proxy-branch-list
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The proxy passes the refs on the Terraform list and no other valid ref name. The default carries exactly what `loopctl state push` sends. I found no ref that passes and should not, and no list value that Terraform accepts and the proxy reads as something wider.

## Checked

- Gates: my own `gate_stamp` run was green at fingerprint 6342e5cb2d52: pre_commit, cli_tests and r1 to r5.
- Matching, by feeding raw packets to `check_refs`: refused were `refs/heads/loop-state/`, a trailing space, another case, `refs/loop-landed`, a bare `refs/heads/hermes/`, `refs/heads/refs/loop-landed/x` and a bad byte after the name. The names that pass beside the intended ones hold a newline or `..`, and `git check-ref-format` refuses those names. The old code passed the same kinds under `hermes/`.
- Terraform validation, with `terraform plan` on the copied block: refused were a newline, tab, comma, `@`, non-ASCII letter, null entry, null list, leading slash or dash, a double slash and a `.` segment. So no accepted entry can split into two at the proxy, or hold `${`.
- Loop state: `statesync.py` of the installed loopctl pushes `refs/heads/loop-state` and `refs/loop-landed/*` with `--atomic`, never with force. The default covers both.
- r1 to r5: read each test against its `fails_when`. They run real git through the script from the rendered job, with the list taken from variables.tf through the services.tf expression.
- Mutations, in a scratch copy, running test_hermes_git_push.py: a prefix match for exact entries fails r2's test, checking only the first ref fails two cases of r3's, and a fixed list in the code fails r4's and the empty-list test.
- r6, by reading: ADR 0091 is a draft, supersedes ADR 0080, says the Terraform list decides, and keeps its other requirements. It names changing, overwriting and deleting the shared loop state, signatures and grants included, with no pull request. In ADR 0080 only the status and a Corrections line changed. Holds.
- r7, by reading: SOUL.md and the component page name all three defaults, and the component page names `hermes_push_branches` and its file. Holds.
- `kmctl check` passes with one warning.

## Findings

None.

## Notes

- Terraform accepts `refs/` and `refs/heads/`, which allow every branch, main included. That follows the documented meaning of a prefix and is the operator's choice.
- Terraform also accepts a few names git refuses, such as `x.lock` and `a.`. They match nothing that git accepts, so they fail closed.
- Dropping `ref != name` from `allows` leaves the tests green. Git itself refuses a name that ends in a slash, so nothing gets through.
- `kmctl check` warns that ADR 0091 has 501 words, one over its cap.
- The docstring of git_push_proxy.py (line 2) and a comment in hermes.hcl (line 589) still cite ADR 0080, which is now superseded. What they say is still true.
- I did not test against GitHub itself.
