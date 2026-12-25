---
type: eval
title: 'Eval: setup-ov-sync-ci-skill'
description: 'Definition of done for setup-ov-sync-ci-skill: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-06T16:21:20+00:00'
slug: setup-ov-sync-ci-skill
signoff:
  signer: human:jasperginn@gmail.com
  hash: 92a6385bb0eb11ca285c7dba7e5d38fe3f17255e7d010367625aa6ed0b8092d9
  at: '2026-12-06T16:21:20+00:00'
verified:
  by: human:jasperginn@gmail.com
  at: '2026-12-06T16:21:20+00:00'
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the setup-ov-sync-ci skill is tracked by git, named setup-ov-sync-ci with a description, every repo path it cites exists, and its one caller workflow template has no pull_request or pull_request_target trigger, id-token write, environment lab, cancel-in-progress false, and only declared inputs for lab-auth and openviking-sync
  Fails when: the test file fails, or .gitignore ignores the skill
- r2 (judgment): the skill checks the lab side (caller with ov_sync on origin/main, prefix, Vault role, lab Environment) before touching the target repo, lands the workflow only as a pull request, pins this repo's origin/main SHA, and after the merge starts and watches the first run
  Fails when: the skill pushes to the target repo's main, skips a lab-side check, pins a branch or tag, or never confirms the first run
- r3 (judgment): onboard-repo's last step and the sync how-to link to the new skill, and the how-to still meets the how-to skeleton
  Fails when: either link is missing or broken, or test_how_to_skeleton fails
