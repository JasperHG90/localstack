---
type: verdict
title: 'Verdict: openobserve-evals-from-git reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-evals-from-git: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T13:47:46+00:00'
slug: openobserve-evals-from-git
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The push script, files, Terraform resource, README and docs are sound, and a run against a fake seeded with the live GET rows sends zero writes, so adoption without churn holds. One gap blocks: the filter-operator check, which exists to stop a filter that matches every span (P3, G2), lets through a condition with no operator at all. A one-key typo in a file reaches OpenObserve and the job gets activated.

## Checked

- Gates: `gate_stamp openobserve-evals-from-git` came back green (fingerprint 3873102e…). pre_commit and cli_tests passed, r1 to r6 passed (5, 7, 7, 2, 2 tests), and r6 ran 1907 tests plus kmctl check.
- Diff: `git diff --cached HEAD` in the worktree (15 files). `git diff --cached main` also shows unrelated changes because main has moved on. I read the script, every evals file, the services.tf block, the test file, the README, the okf section and how-to Step 5 in full.
- Live adoption (r7, judgment): I fetched providers, score_configs, scorers, eval_jobs and datasets read-only from the live API, seeded the test fake with those rows and ran the script. It exited 0 with no writes. The live template matches the .txt byte for byte, including its trailing newline. Null fields (categories, healthyThreshold, outputSchema, traceConfig, sessionConfig) and server fields (health, pipelineId, version, globalVersion) normalize away. Because every object is found by name and nothing is written, entityIds stay and the active job gets no activate call. I judge r7 plausible.
- Spike 3 output: POST and PUT replies for score configs and scorers carry entityId and version, which `remember` depends on, and a new job POST returns status draft, so the script activates it.
- r2 tests: the second-run test asserts `writes() == []` and that versions are unchanged. The adoption test asserts no non-activate POST and a single job. The re-point test asserts the PUT order score_configs then scorers, and no dataType in the body. Each assertion matches its fails_when.
- r3 tests: unknown or wrong-case operator, missing scorer, config, provider or template, and a changed dataType each give a non-zero exit and an empty write log. They hold for the cases they cover, but none covers a missing operator (f1).
- r4: the test pins triggers_replace = timestamp() and a depends_on that includes terraform_data.openobserve_providers. The block matches the sibling pushes.
- r5: the README names every kind, every operator and every key, and says a paused job is turned back on.
- Docs: the okf section, the index description and how-to Step 5 agree with the code. `just apply` exists in deployments/applications/justfile.
- Pre-existing red fix: the three history allowlists now include the deck that fd099488a added. That is a legitimate history exemption.

## Findings

- f1 (bug, blocking): `bad=$(jq ... select(.filterType == "condition") | .operator | select(. as $o | $ops | index($o) | not)] | join(" "))`. When a condition lacks `operator`, the select yields null and `[null] | join(" ")` is "". I copied the shipped job, renamed condition 1's `operator` key to `operater`, and ran the script against the fake. It exited 0, POSTed the job with that condition and activated it. A condition object whose `filterType` is missing or misspelled skips the check entirely. The plan's danger is that an unknown operator makes the filter match every span. A missing operator is the same unknown, and the README and okf page both say every operator is checked. Fix: require every object under filterCondition that is not a group to be a condition with a string operator in the allow-list. Count failures with `length > 0`, not with a joined string. Add a validate test with the operator key removed.

## Notes

The comparison drops `isActive` and `status` as server-owned. That is right for these four kinds today. If OpenObserve adds new server fields to GET rows, every apply would PUT again, and the second-run test against a seed of live rows is the place to catch that.
