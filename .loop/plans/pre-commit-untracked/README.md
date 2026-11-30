---
type: plan
title: 'Plan: pre-commit-untracked'
description: Make just pre_commit run every hook on untracked, non-ignored files too, so a new file fails the gate instead of the later commit.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T08:21:40+00:00'
slug: pre-commit-untracked
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# pre-commit-untracked

Relayed from: mlflow-tracing, whose new `cli/tests/test_mlflow_tracing.py` passed the stamp and then failed ruff at commit.

## Intent

`just pre_commit` (the `justfile`) runs `prek run --all-files`, and prek takes
"all files" from git's index. A file nobody has staged yet skips every hook,
so the loop's stamp passes and the commit hook fails later. That happened on
mlflow-tracing (11 ruff errors in a new test) and cost a review round past the
cap. The recipe moves to a script, `new:scripts/pre_commit.sh`, that passes
prek every tracked or untracked file git does not ignore and that exists on
disk. It worked when a new, unstaged Python file with a lint error makes
`just pre_commit` fail.

## Problems

- P1: `just pre_commit` skips files that are not yet in git's index, so the stamp passes on code the commit hook then refuses.

## Goals

- G1: The gate checks the same files the commit will contain, staged or not.

## Outcomes

### O1: just pre_commit runs hooks on untracked, non-ignored files and skips ignored and deleted ones
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `justfile`, `new:scripts/pre_commit.sh`, `new:cli/tests/test_pre_commit_files.py`
- checked by: a new `new:cli/tests/test_pre_commit_files.py` that runs the script in a temporary git repo with a stub prek and checks which files it receives
- seen by: operator

## Could invalidate this plan

- none
