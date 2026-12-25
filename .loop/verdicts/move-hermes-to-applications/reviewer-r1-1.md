---
type: verdict
title: 'Verdict: move-hermes-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-hermes-to-applications: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:32:56+00:00'
slug: move-hermes-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean and complete. The Dockerfile, `openviking_tools/` and `register-cron.sh` moved with `git mv` (100% similarity). `SOUL.md`, `skills/` and `ov_auth_proxy.py` stayed where `services.tf` reads them. The new justfile matches `applications/dash/justfile` and builds from the folder it sits in. No jobspec, heredoc or `services.tf` text changed. Pass.

## Checked

- Diff against merge-base ece71bfe9, staged tree; read every changed file in full.
- Stale paths: `git grep` for `services/hermes/(Dockerfile|openviking_tools|register-cron)` and `rebuild_hermes` outside `.loop/`. The only hits are in accepted ADR bodies (0019 line 42, 0020 lines 39 and 77), which `## Corrections` lines now cover, and in the embark justfile comment (see Notes). The `hermes/Dockerfile's shape` comments in the dash and registry-ui Dockerfiles still read true.
- Dockerfile: its one `COPY openviking_tools ...` resolves under `applications/hermes/` with `.` as the build context. `test_hermes_version.py` asserts the COPY lines and that `DOCKERFILE.parent / openviking_tools/__init__.py` exists, so the test follows the move.
- register-cron.sh: it has no repo-relative paths (only the gateway URL and env vars), so the move cannot break it.
- justfile: `just --list` shows `rebuild` and `show`. `show` prints `ghcr.io/jasperhg90/hermes:0.23.4-2` from the worktree and from an unrelated cwd. `_check` fails on an empty tag. The rebuild runs `docker build -f Dockerfile .` in the folder, the same as the old recipe's context.
- Tests: `WRAPPER` uses the new `HERMES_IMAGE`, and `HERMES` still points at the staying SOUL.md. `test_hermes_save_skill.py` reads only files that stayed. The three hermes test files pass (52). The full cli suite passes: 916 passed. `scripts/tf_validate.sh` succeeds, and `kmctl check` and `kmctl check --base main` report all checks passed. I did not run gate_stamp, as the briefing said.
- Eval rows: r1 to r3 are command rows, and I re-ran their parts by hand. Note that r1's `grep -q build` matches `rebuild`. r4 (judgment): no stale moved path remains outside accepted record bodies and `.loop/`. Accepted record bodies kept their text, and 0019 and 0020 each got a dated Corrections line. The jobspec, heredoc and services.tf diff is 0 lines. r4 holds.
- Editing accepted records' `sources` front matter: `.claude/rules/okf-bundle.md` (constraint accepted-records-keep-their-text) bans rewriting a record's text and asks for a dated Corrections line for each stale fact. `sources` is index metadata that `kmctl check` requires to resolve, and `kmctl check --base main`, which warns when an accepted record's existing lines change, stays silent. The openviking move on main set the same precedent. I judge the edit acceptable. ADR 0023 has only a sources change and no body path to correct, so it needs no Corrections line.
- README: its claims (base, jq, faster-whisper, the plugin, the wrapper; where the tag is set; the test file names; which files stay) match the code.

## Findings

None.

## Notes

- The plan's intent says this ticket rewords the `rebuild_hermes` comment in `deployments/applications/services/embark/justfile`. The implementer left it because the embark worktree already rewords it ("the hermes and dash image recipes use"), and editing it here would conflict with that branch. Until embark lands, main carries one stale recipe name in a comment. That is harmless, and the embark ticket (stage: fixing) closes it.
- ADR 0042 is still draft, and the README links ADR 0019, not 0042. That is fine.
