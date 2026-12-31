---
type: verdict
title: 'Verdict: triage-label-through-lab-auth reviewer round 1'
description: 'reviewer verdict for round 1 of triage-label-through-lab-auth: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T20:31:49+00:00'
slug: triage-label-through-lab-auth
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the operator asked. The label's event comes in through `lab-auth`, nothing in the repository opens a public path, and one narrow Vault role serves every repository. I found no way for another workflow, a branch copy, a fork or another person to get the signing secret. All six findings are wrong or missing sentences with plain fixes, so none needs another review.

## Checked

- **Gates.** I ran `gate_stamp`: green on fingerprint f5f8b08e. `pre_commit`, `cli_tests` and rows r1 to r8 all exited 0.
- **Who gets the secret.** The role binds `repository_owner_id`, `actor_id`, `environment` and `job_workflow_ref` by exact string, and its policy reads one path. GitHub's API gives 8079803 as the operator's id. A caller cannot add steps or environment variables to the called job. The job has no checkout, so the caller's files cannot shadow a Python module.
- **Leaks.** The script masks the secret before it posts, starts no program, and prints only the status and Hermes's reply. `lab-auth` masks the Vault token before it exports it.
- **Another repository as caller, private ones included.** The caller grants `id-token: write` and the called job asks for no more. localstack is public, so a private repository can call it. The `lab` Environment is the calling repository's own. The spike ran this from a private repository, but with the shared file in the same one. The case across two repositories, the Vault login and a right signature wait for the live test after the merge.
- **The script on a runner.** By reading: `shell: python` runs a file on ubuntu-latest, it needs only the standard library, and `sys.exit` with text exits 1 and prints the `::error::` line to stderr, which the runner reads. I did not run it on a runner.
- **Way in.** The tailnet policy lets `tag:ci` reach the edge on 443, HAProxy sends the name to agentgateway, and its route matches the exact path for POST.
- **Eval rows.** I opened each test. r1 works out the `if` for all four combinations. r2 and r3 render the role and policy with Terraform and compare exact values. r4 to r6 run the real script against a made-up server, with the HMAC worked out by the test. r7 compares the parsed page and file. r8 reads the tracked files. Each asserts its `fails_when`.
- **Leftovers.** I searched the repository for Funnel, port 8443, the removed page, ADR 0085 and `vault_ci_callers`.

## Findings

- **f1**: the comment above the script is wrong about where the secret comes from. Say that Python reads it from Vault, and that it is never in an argument.
- **f2**: the operator accepts this record on the pull request, so its risk has to be right. The key alone is enough to forge the operator's label. What still protects GitHub is that each draft needs approval.
- **f3**: the action's own input text, its README and the reference table contradict the new role. The paragraph further down the reference page is already right.
- **f4**: the `rate_limit` comment describes the App's webhook, which is not used. The jobspec changes in this ticket anyway, so fixing it costs no extra restart. Rename the test heading too.
- **f5**: put back the advice for when no message comes, and say that starting a green job again does nothing.
- **f6**: add the workflow to `sources` in both pages and wrap the two lines.

## Notes

- GitHub compares strings in `if` without case, so a label `hermes` starts the job. Hermes's filter then drops the event and the run is red. That is safe, and the how-to asks for the capital H.
- `main` of localstack has no classic branch protection (GitHub's API answers 404; I did not check rulesets). ADR 0087 rests on who can change `main`, so the operator may want it.
- When Vault cannot be reached, the error shows status 0 without the reason. Printing the reason would help, but nothing asks for it.
- The briefing held no checklist lines.
