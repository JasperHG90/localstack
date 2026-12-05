---
type: verdict
title: 'Verdict: move-openviking-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-openviking-to-applications: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:25:06+00:00'
slug: move-openviking-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean. The four image-build files are pure renames (Dockerfile and patch at 100% similarity), ov.conf.json stays where Terraform and the prek hook read it, and every reference to a moved file outside .loop/ now names applications/openviking/. No heredoc or jobspec text changed, and ADR 0021's body is untouched with only an appended dated Corrections section. Pass.

## Checked

- Staged diff against main (`git diff --cached -M`), and every changed file read: the moved justfile and README in full, the services.tf hunk with 40 lines of context, the three tests, the .okf and docs pages, check_openviking_config.py.
- services.tf:465 and :468 are `###` comments above `resource "nomad_job" "openviking"`, outside the `locals` templatefile call and outside the jobspec templatefile, so they change no state. No .hcl jobspec or heredoc is in the diff.
- `git grep -n 'services/openviking/' -- ':!.loop'`: every hit names ov.conf.json (stays), except ADR 0021:45, which is the accepted body correctly left alone and corrected by the new line at :71. The plan's other listed files (ov-dash.md, openviking-vision-models.md, openviking-identity.md, oidc.tf:618) only mention ov.conf.json, so they correctly needed no edit.
- ADR 0021: diff is a pure append of `## Corrections` plus one dated line; no earlier Corrections heading existed.
- justfile: `just --justfile applications/openviking/justfile show` and `cd applications/openviking && just show` both print `ghcr.io/jasperhg90/openviking:v0.5.6-2` and `ghcr.io/volcengine/openviking:v0.5.6`. dotenv path `../../.devcontainer/.env` matches dash and ov-sync-consumer and resolves to the repo's .devcontainer/.env. `build` uses `-f Dockerfile.openviking .` with the folder as context, and the Dockerfile's only COPY source, keep-paid-results.patch, is in that folder.
- Eval r1: the tests open IMAGE_DIR = applications/openviking for the patch and Dockerfile and read ov.conf.json at its staying path, so a missing moved file fails them. Full `uv run --directory cli pytest -q`: 916 passed. r2: show greps a non-empty jasperhg90 tag, confirmed above. r3: `scripts/tf_validate.sh` exit 0. r4 (judgment): judged by the grep, the ADR diff and the services.tf context above; holds.
- `prek run openviking-config --all-files`: Passed; its `files` pattern still targets the jobspec and ov.conf.json, neither moved. `just pre_commit`: passed. `kmctl check`: all checks passed.
- I did not run gate stamp, per the briefing.

## Findings

None.

## Notes

- Dockerfile.openviking:23 still names services/embark/Dockerfile.embark; left for the embark ticket as the briefing says.
- Two edited lines run past 80 columns (services.tf:465, README.md:49). Cosmetic, not worth a round.
