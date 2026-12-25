---
type: verdict
title: 'Verdict: move-registry-ui-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-registry-ui-to-applications: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:20:44+00:00'
slug: move-registry-ui-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

Pass. The move is a clean `git mv` of `backend/` and `frontend/` (all 22 files at 100% similarity except the one-line `main.py` docstring). The old folder is gone, the new justfile matches `applications/dash/justfile` line for line apart from the names, and every reference outside `.loop/` points at the new path.

## Checked

- Stale paths: `git grep 'services/registry-ui/'` hits only `.loop/` files (plans, evals, events, verdicts, spikes). `git grep rebuild_registry_ui` hits only the plan. No `cli/`, `scripts/` or `.pre-commit-config.yaml` reference to the moved code. Only `main.py` and nothing else in the moved tree names a `deployments/` path.
- Justfile: tag greps run against `../../deployments/applications/services.tf` and resolve to the 0.1.0 tags at services.tf:859-860. `just show` works from the folder and from `/tmp` via `--justfile`, because just runs backticks from the justfile's directory. `_check` exits 0. Both rebuild recipes depend on `_check _login`. Build contexts (`-f backend/Dockerfile backend`, `-f frontend/Dockerfile frontend`), `--pull --platform linux/arm64` and image names match the removed `rebuild_registry_ui_*` recipes. The dotenv path matches the old justfile's, which sat at the same depth. Both Dockerfiles copy only from their own context.
- `test_main.py:105` reads `parents[2] / "frontend" / "index.html"`: tests/, then backend/, then registry-ui/. The relative layout is unchanged, so it still resolves. Suite: 55 passed, 1 deselected (cluster marker).
- Eval rows, run by me from the worktree (no gate stamp, per the briefing): r1 command passes (pytest, `--list` shows rebuild-backend/rebuild-frontend/show/test, old folder absent). r2 passes (`show` prints ghcr.io/jasperhg90/registry-ui-{backend,frontend}:0.1.0). r3 `scripts/tf_validate.sh` reports both roots valid. r4 (judgment): the staged diff touches no `.tf`, `.hcl` or heredoc, and no decision record. No accepted record names the old path, so no Corrections line is needed.
- How-to: title, four H2s in order, Steps 1-4 numbered without gaps. Step 3 `cd applications/registry-ui` then the new recipe names. Step 4's `cd ../../deployments/applications` is correct relative to Step 3. Front matter `sources` now names the new justfile.
- README claims: the port numbers, SQLite cache (`registry_store.py`), oauth2-proxy, and the Where it runs table (`nomad_job.registry_ui` services.tf:855, `registry_ui_credentials` secrets.tf:69, `registry_ui_data` infra services.tf:178, `oauth2_proxy_registry_ui` infra services.tf:764) all match the code. The recipe table matches the justfile.
- `.okf/components/registry-ui.md` keeps the jobspec, services.tf and secrets.tf under the applications root and moves the code and justfile to a new block. `sources` repointed. `kmctl check`: all checks passed. Repo README line 44 ("such as dash and ov-sync-consumer") stays true.

## Findings

None.
