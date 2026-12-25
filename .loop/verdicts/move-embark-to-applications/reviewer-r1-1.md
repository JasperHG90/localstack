---
type: verdict
title: 'Verdict: move-embark-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-embark-to-applications: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:29:00+00:00'
slug: move-embark-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean. Measured against the merge-base (a63562e), the staged change touches 7 files: three git renames into `applications/embark/`, path edits in two `.okf` pages, one HCL comment in `services.tf`, and one comment in `Dockerfile.openviking`. `just show` prints a real tag, both Terraform roots validate, no stale path to a moved file is left, and no jobspec or heredoc text changed. Two small text issues remain, neither blocking: the justfile comment points at a hermes justfile that does not exist yet, and three README lines run past 80 characters. Verdict: fix.

## Checked

- Diff scope: `git diff --cached main` also shows main's registry-ui move, because the worktree was branched before that move landed on main. The diff against the merge-base `a63562e` shows only the 7 embark files.
- r1: `just --justfile applications/embark/justfile --list` works. `Dockerfile.embark` is present at the new path and gone from the old one. `config.toml`, `models.json` and `pull.sh` are still in `deployments/applications/services/embark/`.
- r2: `just --justfile applications/embark/justfile show` prints `jetson image : ghcr.io/jasperhg90/embark-jetson:v0.2.4` and `base image : ghcr.io/jasperhg90/embark:v0.2.4`. `_base` takes the non-SELF branch, so the new `../../deployments/applications/services.tf` path resolves. `Dockerfile.embark` has no COPY or ADD, so the build context needs nothing beyond the Dockerfile.
- r3: `scripts/tf_validate.sh` exits 0. Both roots print "configuration is valid". The only warnings are deprecations that were already there.
- r4 (judgment): `git grep -E 'services/embark(/|\b)'` outside `.loop/` finds only `embark.hcl` and the three files that stayed. The same goes for `container-registry.md`, `respond-to-a-retrieval-quality-alert.md`, and `services.tf:389`, which names `pull.sh`. No hits remain for `embark/README`, `embark/justfile` or `embark/Dockerfile`. `services.tf:407` is a `#` comment inside the HCL `vars` map literal passed to `templatefile()`. It is not inside a string or a heredoc, so it is not stored state and the plan does not change. No `.hcl` jobspec and no decision record is in the diff.
- Openviking merge: I built a commit from the openviking worktree's staged tree, which renames `Dockerfile.openviking` to `applications/openviking/`, and ran `git merge-tree` against a commit of this tree. It merged with no conflicts. The merged `applications/openviking/Dockerfile.openviking` line 23 reads `as applications/embark/Dockerfile.embark.`. A merge-tree run against current main is also clean. Openviking has not landed on main, so main still has the file at its old path.
- I read the moved README, justfile and Dockerfile in full. The README's claims match: the tag source, the Where it runs table (`nomad_dynamic_host_volume.embark_data` is in the infrastructure root), and the recipe list matches the justfile. `.okf/summary.md` has no embark paths.
- Per the briefing, I did not run gate_stamp.

## Findings

- f1 (docs, non-blocking): `applications/embark/justfile:11` now says the lockstep matches `applications/hermes/justfile`. That file does not exist on main or in this tree. Hermes is still in `building`, and `rebuild_hermes` in `deployments/applications/justfile` is still the real thing. If this ticket lands first, the comment is false until hermes lands. Either keep `rebuild_hermes` and let the hermes ticket update it, or land after hermes.
- f2 (nit, non-blocking): the README edits put full paths into prose lines that were wrapped before. Lines 5, 58 and 92 of `applications/embark/README.md` now run past 80 characters. `Dockerfile.embark:20` does the same. Rewrap them.
