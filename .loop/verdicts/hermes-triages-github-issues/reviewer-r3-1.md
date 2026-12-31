---
type: verdict
title: 'Verdict: hermes-triages-github-issues reviewer round 3'
description: 'reviewer verdict for round 3 of hermes-triages-github-issues: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T12:35:52+00:00'
slug: hermes-triages-github-issues
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

Both findings are fixed and I could not get a tool to run in the triage profile outside a triage. The main profile keeps its tools. `gate_stamp` is green, fingerprint 00bd2741e1b5: both gates and all 20 rows.

## Checked

I ran the real Hermes 1.1.2 on the job's own files, once as they are and once without `disabled_toolsets`, so that only the guard was left. `HERMES_HOME` was a symlink to the data folder in both runs.

- **A cron delivery to `bot-chat:triage`.** My reproduction from round 2. No shell ran in either run.
- **A cron job of the triage profile itself**, fired by the gateway's ticker. With only the guard, Hermes logged that every tool call was refused. No shell ran in either run.
- **`hermes -p triage chat`**, started as its own program with the main `HERMES_HOME`. `terminal` and `read_file` were refused by the guard alone, and not offered with the toolsets off.
- **The main profile through a symlinked home.** Its `terminal` call passed the guard and went to the ssh sandbox. `in_triage_profile` resolves both paths, so the symlink does not matter.
- **Threads and subagents.** Read `hermes_constants.py` and `plugins_dispatch.py`. A guard that raises or times out blocks the call. In the triage profile `execute_code` and `delegate_task` are refused themselves, so nothing inside them starts.
- **The triage itself.** My copy of `live/real.py` passed every check on the newly rendered files.
- **The new test.** `test_only_a_triage_run_gets_a_tool_in_the_triage_profile` fails if the guard lets a tool through on any of five platforms, direct or in a `tool_call`, and it checks that the main profile keeps `terminal`.
- **The setup script and the component page.** The `rm -rf` comes before the copy, and the page describes what the code does.

## Findings

- **f1** (resolved in round 2). Not touched since.
- **f2** (resolved in round 2). Not touched since.
- **f3** (resolved in round 2). Not touched since.
- **f4** (resolved in round 2). Not touched since.
- **f5** (resolved in round 2). The run still sees nothing about the operator.
- **f6** (resolved). `github_triage.py`, `in_triage_profile` and `guard`, and `disabled_toolsets` in `triage_profile.yaml`. Each of the two layers held on its own for the cron delivery, the profile's own cron job and the separate program.
- **f7** (resolved). `hermes.hcl`, line 183.

## Notes

- `in_triage_profile` compares with `HERMES_HOME`. A program started with `HERMES_HOME` set to the profile's own folder would look like the main profile to the guard, and only `disabled_toolsets` would hold there. I found nothing in the job that starts one like that.
- Still not tried by anyone: a real login of the email adapter, the MacBook itself, real GitHub events and Funnel. The test issue after the deploy covers the last two.
