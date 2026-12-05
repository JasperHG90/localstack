---
type: verdict
title: 'Verdict: move-dash-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-dash-to-applications: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:58:45+00:00'
slug: move-dash-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean and does what the plan asks. Both folders moved with `git mv`, `tiles.json` stayed beside the jobspec, no `.tf`, `.hcl` or heredoc changed, the new justfile works from any directory, and every gate I re-ran passed. Three small doc points remain, none blocking: the decision index line is out of sync with the record's front matter, the README Layout row says "and the rest" about app folders that do not exist yet, and the deprecated OpenViking dashboard proposal still names the old dash folder, which the plan listed for an update.

## Checked

- Gates, run by hand from the worktree, because the `gate_stamp` call was refused by the permission system in my session: `just pre_commit` passed every hook and left the tree unchanged. `uv run --directory cli pytest -q` gave 916 passed. `scripts/tf_validate.sh` reported both roots valid. `kmctl check` printed "all checks passed".
- r1: `uv run --directory applications/dash/backend pytest -q` (through `just test`) gave 76 passed, 2 deselected. `--list` shows `rebuild-backend`, `rebuild-frontend`, `show` and `test`. `tiles.json` is present and `deployments/applications/services/dash/` holds only `tiles.json`. `SHIPPED_TILES` uses `parents[4]`, which is the repo root for `applications/dash/backend/tests/test_tiles.py`, and the shipped-tiles tests read the real file, so a wrong path would fail them.
- r2: `just show` prints `ghcr.io/jasperhg90/dash-backend:0.3.0` and `dash-frontend:0.3.0`, which match `services.tf` lines 837-838. I ran it from the repo root, from inside `applications/dash`, and from `/tmp` with `--justfile`, and got the same output each time. The dotenv path and the backtick lookups match `applications/ov-sync-consumer/justfile`. `_check` exits on an empty tag, and both rebuild recipes depend on `_check` and `_login`. The build contexts (`backend`, `frontend`) match the old recipes.
- r3: `scripts/tf_validate.sh` passed.
- r4 (judgment): `git diff --name-status` against the merge base lists only R100 renames, three edited Python files (two docstrings and the `test_tiles.py` path), and docs, `.okf`, README and justfile edits. No `.tf` or `.hcl` file changed. The only decision record touched is the new draft 0042. No accepted record was edited. `git grep services/dash` outside `.loop/` finds `dash.hcl`, `tiles.json`, the `services.tf` `file()` call, and one stale directory reference in `.okf/proposals/openviking-dashboard.md` (f3). `.okf/nodes/ubuntu.md` names `tiles.json`, which stayed, so it is correct. `.pre-commit-config.yaml` never covered the dash backend, so the move changes no hook coverage.
- How-to skeleton: `rebuild-the-dash-images.md` still has four H2 sections and steps numbered 1 to 4. `test_how_to_skeleton.py` passes. Step 4's `cd ../../deployments/applications` is correct after step 2's `cd applications/dash`.
- ADR 0042: draft status, Context, Decision ("We chose X over Y because Z") and Consequences, with a 178-word body. It agrees with the plan and with `.claude/rules/terraform-file-layout.md`.
- I read `applications/dash/README.md` against the justfile and `services.tf`. Its recipes, tags and paths are correct.

## Findings

- f1 (docs, non-blocking): `.okf/decisions/index.md` describes ADR 0042 as "... while the Nomad jobspec and every file Terraform reads at apply time stay in deployments/", but the record's front matter `description` now reads "jobspecs and files Terraform reads stay in deployments/". Every other index line copies its record's description word for word (for example 0041), so the index was generated before the description was shortened. Re-run `kmctl check --fix` instead of editing the index by hand.
- f2 (docs, non-blocking): the `README.md` Layout row says `applications/` holds "one folder per app ... (dash, `ov-sync-consumer` and the rest)". Today `applications/` holds only those two app folders, while hermes, registry-ui, embark, driftwatch and others still keep their code under `deployments/applications/services/`. Drop "and the rest", or say the other apps move in later tickets, so the row is true when this commit lands.
- f3 (docs, non-blocking): `.okf/proposals/openviking-dashboard.md:113` says "Measured from `deployments/applications/services/dash`". The plan's Intent lists this file for an update. The backend and frontend it measured now live in `applications/dash/`, and only `tiles.json` stayed. A one-line edit fixes it, for example "Measured from `applications/dash` and `deployments/applications/services/dash/tiles.json`".

## Notes

`gate_stamp` was refused by the session's permission classifier, so no reviewer stamp was recorded for this round. The gates above were run directly. `.okf/components/dash.md` still says the suite passed with 75 tests on 2026-10-19. That line was already there before this change and is dated, so I left it alone.
