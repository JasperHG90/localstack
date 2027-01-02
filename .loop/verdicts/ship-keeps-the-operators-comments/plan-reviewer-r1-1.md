---
type: verdict
title: 'Verdict: ship-keeps-the-operators-comments plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ship-keeps-the-operators-comments: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T20:26:30+00:00'
slug: ship-keeps-the-operators-comments
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and R1 is settled for short outages. One claim under O3 is false: `get_pull_request_status` does not show the checks of a repository that uses GitHub Actions. The fix is one line of the plan. The rest can be built as written.

## Checked

- R1: read the spike's outcome, output and script. It ran the webhook route in the profile `ship` and answers the risk for short outages. Its main profile had no fallback, while the live one has. Hermes 1.1.2 reads the fallback from the routed profile's own config (`_refresh_fallback_model` in `gateway/run_config_loaders.py`), so ship does not get the main profile's.
- O1: read `queue`, `start`, `finish` and `follow` in `github_ship.py`. `body` keeps the last task, and `handed` stays 0 after a run that ended without an answer, so the data is there.
- O3: read the source of `@modelcontextprotocol/server-github` 2025.4.8, and asked GitHub for the status and check runs of the head of pull request 283.
- O4: read the draft's diff. The code matches the prose.
- Problems, goals and outcomes match the prose. No test was run.

## Findings

- p1: the server's `getPullRequestStatus` calls `/commits/SHA/status`. For the head of pull request 283 that gives `pending` with `total_count` 0, while its three check runs (`lint`, `suggest`, `knowledge`) all succeeded. Ship would read that its checks are still running, and could wait for them or say so in its answer. The tests planned for O3 test only what the guard lets through, so building would not show this. The plugin already passes on failed checks with their logs, so dropping the tool is the smallest fix.

## Notes

- O1: do not count the carried task as something new in `follow`. It would reset the count of tries or start a run without a comment, which the plan leaves out.
- O3: the argument is `pull_number`, and `permits` checks only `issue_number`. Compare it with the run's own number, and refuse when there is no pull request yet.
- O4: the draft also changes the prompt in `config.yaml`, which the outcome's `touches` does not name. Add it while revising.
