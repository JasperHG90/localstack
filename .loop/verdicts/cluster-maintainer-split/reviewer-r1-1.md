---
type: verdict
title: 'Verdict: cluster-maintainer-split reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-split: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T12:49:43+00:00'
slug: cluster-maintainer-split
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The split itself is sound. Each program refuses the other's credentials, the maintainer has no path to Hermes, Hermes gets 403 from it, and the pull request's tests are carried over. It fails on the module's own recipes: three of the five public ones that the README documents do not work. `just build` and `just test-board` never link, and `just test` fails in a normal checkout. The pre-commit hook and every eval row are green, so nothing else shows this.

## Checked

- Gates: `gate_stamp` is green on fingerprint 5839ce55f923 for pre_commit, cli_tests and rows r1 to r5, r7 and r8. `go test -race ./...` passes and `go mod tidy -diff` is empty.
- Rows r1, r2, r5 and r8: read the tests, then broke the code in a scratch copy. Removing `Refused`, `MEMORY_DIR` or `GITHUB_TOKEN_FILE` from the forbidden lists, or the module's own folder from `editable`, each failed the matching test. The refusal tests run the built binaries.
- Row r3: read only. The test compares the exact sorted list of eight names. My mutation did not compile, so it proves nothing.
- Row r4: read only. The import test uses `go list -deps` with the grafeo tag. A search of the maintainer's code finds Hermes only as a refused caller and as a watched component.
- Row r6 (judgment): holds. I compared every test file with be787ae8. The only test dropped is `TestHermesIsAskedButNeverInALoop`, which tested the removed Hermes tools. The others differ in package names, the moved helpers, the branch prefix and the path depth, and no assertion is weaker. `just test-memory` ran here and both Grafeo tests passed.
- Recipes: in a scratch clone, `just grafeo` built the library, then `just build`, `just test-board` and `just test` failed as described below.
- Port: diffed each source file against the pull request. Behavior is the same apart from Hermes, the per-program settings and the maintainer's in-process conversations. The known defects held by cluster-maintainer-write-limits are not raised.
- ADR 0069, the module README and the root README: apart from the recipes, I found no claim that the code contradicts. The ADR says the orchestrator is not built.

## Findings

**f1** (blocking). With `lib/riscv64/libgrafeo_c.a` in place, both recipes stop at `ld: cannot find -lgrafeo_c`, and the linker line shows `-L` with the host's path. The pull request used the fixed path `/src/lib`. With `-L/repo/applications/cluster-maintainer/lib/riscv64` in the scratch copy, `just build` made both binaries and `just test-board` passed.

**f2** (blocking). In a clone with a real `.git` owned by uid 1000, `TestProgramsDoNotShareAgentPackages`, `TestDiagnosticianRefusesAGitHubToken` and `TestMaintainerRefusesClusterSettings` fail, and git in the container reports dubious ownership. This will be the case on main after the merge. Setting `GOFLAGS=-buildvcs=false` in the container made `just test` pass there. The flag could also go on the two commands in `programs_test.go`.

**f3** (not blocking). Rewrap the comment in `scripts/go_named_tests.sh`.

## Notes

- Row r5's two halves share one test name in two packages, and `go_named_tests.sh` is satisfied by one pass. Deleting the maintainer's half would leave the row green.
- No test covers `maintainer check` starting without `LISTEN_ADDR`, `PUBLIC_URL` and `CALLERS_FILE`. Pointing it at the server's settings failed nothing.
- The refusal matches the exact caller name `hermes`, so the deployment ticket must use that spelling in the callers file.
