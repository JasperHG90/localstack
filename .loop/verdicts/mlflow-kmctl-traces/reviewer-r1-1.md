---
type: verdict
title: 'Verdict: mlflow-kmctl-traces reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-kmctl-traces: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:50:44+00:00'
slug: mlflow-kmctl-traces
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The Terraform change is correct and narrow. The glob role is used only for
any_ref callers. The policy reads one path, and the identity role copies the
existing mlflow-terraform role with literal claims. The tests pin rows r1 to
r4 against the real file contents through terraform console. I found nothing
that blocks. Four non-blocking fixes remain. The new decision record was
marked stable without a person accepting it. Two docs and the variable
description overstate what the token reaches. The summary has unrelated cuts
that lose meaning. The how-to's run step assumes a workflow_dispatch trigger.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit, cli_tests and rows r1,
  r2, r3, r4, r5, r8 all pass. Stamp green
  4b35bbae29be7f810b1a95650ea9d3e1cc104f7d9568d85e2817f92cb90303c1.
- Glob: Vault's jwt glob is go-glob. Only `*` is special, a pattern without
  `*` is compared exactly, and the match is anchored at both ends (spike 3
  measured lookalike repos, Environments and workflow files). `*` crosses
  `/`, but it comes only after the fixed prefix `<repo>/.github/workflows/knowledge-audit.yml@refs/`,
  so only the ref can vary. Every other value matches whole. The test also
  rejects glob characters in repository, environment and workflow.
- Terraform: the conditional joins two objects with different attributes,
  all strings, which Terraform turns into a map(string). terraform console
  renders it in the test, and the author's plan applied the same code. The
  validation `any_ref == (ref == null)` stops a string role with a null ref.
  `vault_policy.ci_mlflow` loops over the filtered identity roles, so its
  keys match the caller keys used in token_policies. `mlflow` is already in
  the identity_tokens key's allowed_client_ids.
- r1 to r4 tests: r1 compares bound_claims exactly in both branches and
  checks the claims type. r2 checks the heredoc's only path and capability
  and that the policy is attached exactly when mlflow_user is set. r3 renders
  the role. A changed key reference would fail the console render, and the
  template is parsed and compared with no `{{`. r4 compares the whole caller
  map. Each test fails on its row's fails_when.
- r5: both pages follow the skeleton (gate passes, I read both).
- r6 (judgment): github-actions.md has no kmctl YAML left. It says kmctl is
  no longer a tailnet-only caller, adds the any_ref and mlflow_user fields
  and the glob row, keeps the kmctl-ci key's facts, and links both how-tos.
  The claim that the `previous` job refuses fork PRs holds: I checked it
  against a copy of kmctl's knowledge-audit.yml. Pass.
- r7 (judgment): the step runs straight after lab-auth. Under `set -euo
  pipefail`, a failed Vault read exits. The token is masked before any later
  use. get-by-name runs without -f, so a 404 (spike 5 measured this) gives an
  empty id and then a create; a 401 or 403 also reaches create, which fails
  loudly under -f. The experiment id is never hard-coded. The header uses
  `%20`, and the page says the exporter decodes it, which the OTel SDKs do.
  A step's own `env:` does override `$GITHUB_ENV`, so the warning is right.
  The agent step unsets VAULT_TOKEN. jq ships on ubuntu runners. Pass.
- r8: ADR 0040 names ADR 0035, both rejected alternatives and the residual
  risk from push access, and kmctl check passes. See f1 on its status.
- r9 (judgment): this is a live check after apply and the kmctl change. It
  cannot be judged before apply, so the operator still has to run it.
- Repo rules: no new .tf file (one file per subsystem holds), the new
  comments give reasons, and no client data. The Bifrost how-to's facts
  (`default/bifrost/credentials`, the kmctl_ci key shape) match the code.

## Findings

- f1: ADR 0040 must be `status: draft` until the operator accepts it with
  kmctl accept.
- f2: say the token can also create and write new experiments of its own,
  as plan R1 accepts. Fix the opening sentence of the vault_ci_callers
  description so it does not claim all four values for every entry.
- f3: revert the summary edits this ticket does not need, or trim in a way
  that keeps the meaning.
- f4: list a workflow_dispatch trigger in the prerequisites, or say the step
  needs one.
