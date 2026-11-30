---
type: verdict
title: 'Verdict: mlflow-tracing reviewer round 4'
description: 'reviewer verdict for round 4 of mlflow-tracing: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T07:55:37+00:00'
slug: mlflow-tracing
pass: reviewer
round: 4
body_schema: verdict/1
---

## Summary

This round changes two files: a ruff reformat of the MLflow test file and a
new README in the image folder. The reformat leaves the test logic
unchanged. The README matches the justfile, the Dockerfile and services.tf,
and its claim about `just lock` holds up when tested. Verdict: pass.

## Checked

- Scope: I diffed round 3's tree (faae3782) against this round's
  (99d7f50d). Only `cli/tests/test_mlflow_tracing.py` and
  `deployments/applications/services/mlflow/README.md` changed.
- Test reformat: I parsed both versions of the test file with Python's `ast`
  module and compared the `ast.dump` output. They match, so no assertion,
  regex or message string changed. The split message is an implicit string
  concatenation, and the AST folds it into the same constant.
- README against the code:
  - The four pins in `requirements.in` are listed correctly.
  - The `lock` recipe targets Python 3.11 on aarch64. `build` and `verify`
    use linux/arm64.
  - `push` reads `GITHUB_WRITE_PAT` (and `GITHUB_USER`) from
    `.devcontainer/.env` through the justfile's `dotenv-filename`.
  - Both tags are grepped from `mlflow_base_image` and `mlflow_image` in
    `services.tf` (lines 627 and 628).
  - `../mlflow.hcl` and `.okf/components/mlflow.md` exist.
  - No workflow under `.github/workflows` mentions mlflow, so "CI does not
    build this image" holds.
  - The test asserts `--require-hashes -r` in the Dockerfile, so the
    README's claim that the test fails if the Dockerfile drops it holds.
- The `just lock` claim: in a scratch directory I ran the lock recipe's
  `uv pip compile` with `mlflow==3.15.0` beside `mlflow-oidc-auth==11.5.0`.
  It exited 1 with "mlflow-oidc-auth>=11.5.0 depends on mlflow>=3.16.0". So
  the README's claim that lock fails when the two pins disagree is true, and
  so is the stated lower bound.
- Style: no em dashes, no ` -- `, no semicolon splices, and no tier-1 slop
  words. Prose wraps at 80 columns; only the table rows run longer.
- Gates: I ran `loopctl gate stamp` from the worktree. pre_commit,
  cli_tests and eval rows r1 to r4 passed, and it printed "stamp green:
  840d8ffddb30f65b9336e53ad36ac35bd7472097dfe5ecb41f057644ede47242". The test
  file is now tracked, so pre_commit's ruff and ruff-format checked it.

## Findings

f1, f2 and f3 were resolved in round 3. This round's diff does not touch
them, and they stay resolved. No new findings.

## Notes

- The bump steps run `just release` before `just verify`. So an image whose
  lock is broken reaches ghcr.io before it is checked. The tag is new and
  nothing deploys it until step 4, so nothing breaks, but `build`, `verify`,
  `push` would match the justfile's own "fails here, not on the node"
  comment more closely.
- Nothing checks that the `mlflow==` pin in `requirements.in` matches the
  `mlflow_base_image` tag. Step 1 tells the operator to change both, and
  the README does not claim that lock catches this, so it is not a finding.
