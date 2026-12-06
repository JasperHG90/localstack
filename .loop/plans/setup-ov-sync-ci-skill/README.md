---
type: plan
title: 'Plan: setup-ov-sync-ci-skill'
description: A tracked project skill that adds the openviking-sync caller workflow to an onboarded repository as a pull request and watches its first run.
slug: setup-ov-sync-ci-skill
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-06T16:20:00+00:00'
---

# setup-ov-sync-ci-skill

Relayed from: none

## Intent

`.claude/skills/onboard-repo/SKILL.md` does the lab side of connecting a
repository (Vault caller, ov-sync prefix, both applies) and ends by printing
the caller workflow for the operator to add by hand. Seven repositories
onboarded on 2026-12-06 now wait on that hand step.

This ticket writes a second project skill, SKILL.md in a new
.claude/skills/setup-ov-sync-ci folder, run from this repository with a repo
name. The operator chose: it lives here, and it lands the workflow as a pull
request in the target repo, never a push to its `main`. It:

1. Checks the lab side: the `vault_ci_callers` entry
   `<repo>-openviking-sync` with `ov_sync = true` in
   `deployments/infrastructure/variables.tf` on `origin/main`, its prefix in
   `deployments/applications/services.tf`, the Vault role
   (`vault read auth/jwt-github/role/<key>`) and the repo's `lab`
   Environment. Anything missing: run `onboard-repo` first.
2. Picks the folders: `docs` and `.okf` when present, else asks.
3. Clones the repo into the session scratchpad with `gh repo clone`, writes
   `.github/workflows/openviking-sync.yaml` pinned to
   `git rev-parse origin/main` of this repo, with no `pull_request` trigger,
   commits on a branch and opens a PR with `gh pr create`.
4. After the operator merges, runs `gh workflow run` and `gh run watch`, and
   reads the `N to upload, 0 to delete, 0 failed` line.

`.gitignore` gains an exception for the new folder. onboard-repo's last step
and `docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md` link to
it. A test, like `cli/tests/test_onboard_repo_skill.py`, keeps the skill
tracked, its cited paths real and its workflow template safe.

Outcome: `git check-ignore` does not ignore the new skill, and its test
passes.

## Problems

- P1: After onboard-repo, the operator adds each repository's openviking-sync workflow by hand, with no check that the lab side exists or that the first run worked.

## Goals

- G1: An agent adds a repository's openviking-sync workflow as a pull request and confirms its first run.

## Outcomes

### O1: The setup-ov-sync-ci skill is tracked and tested
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:.claude/skills/setup-ov-sync-ci/SKILL.md`, `.gitignore`, `new:cli/tests/test_setup_ov_sync_ci_skill.py`
- checked by: `uv run --directory cli pytest tests/test_setup_ov_sync_ci_skill.py -q`
- seen by: operator

### O2: onboard-repo and the sync how-to point to it
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.claude/skills/onboard-repo/SKILL.md`, `docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md`
- checked by: reviewer reads both links
- seen by: operator

## Could invalidate this plan

- APM may delete a skill folder under `.claude/skills/` that `apm.yml` does not list. Settled by spike:onboard-repo-skill/3: APM left an unlisted skill byte-identical after install, frozen install and prune, and no APM package ships `setup-ov-sync-ci`.
