---
type: verdict
title: 'Verdict: hermes-asks-analyst reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-asks-analyst: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:42:10+00:00'
slug: hermes-asks-analyst
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All five findings are fixed, and the fixes broke nothing they touched. The change can be committed.

## Checked

- **Scope.** I read the diff between the trees of round 1 and round 2. It touches only the five files with findings. No deployed code changed, so my round 1 review of the guard, plugin, jobspec and gateway still holds.
- **Gates.** I ran `gate_stamp`: green, fingerprint a01c385f, both gates and rows r1 to r8.
- **Mutations: not run this round.** The harness's review freeze refused my command, which would have edited scratch copies. I did not work around it. I checked by reading instead whether each round 1 mutation would now fail:
  - Cron allowed in the guard: the cases `(cron, job)` and `(cron, brief)` call the hook with platform `cron` and the cron flag set, and require a block. The mutated guard returns None there.
  - `SECONDS = 5`: the test requires the line `SECONDS = 570`.
  - No rm entry: the test requires `/opt/data/plugins/ask_analyst` as a word between the start of the `rm -rf` command and the `cp -r` line.
- **r9, by judgment.** Met: the record, the how-to, the gateway reference and the variable's description each say what the row asks.

## Findings

- **f1**: resolved. The test adds email, api_server, discord, cron, jobs on telegram and cron, both again with `BRIEF` running, and a list with `terminal` first.
- **f2**: resolved. The failed-task case needs both the state and the message, and r5 checks the wait and the rm line.
- **f3**: resolved. The first risk now says that only the guard in Hermes limits the token's reach. The broad claim on approvals is gone, and the new text agrees with the correction in ADR 0092.
- **f4**: resolved in step 5.
- **f5**: resolved in the analyst bullet.

## Notes

- The ticket records this round's scope as full, while the briefing called it narrow. Rounds 1 and 2 together cover the whole change.
- After the apply, run the cluster maintainer's playbook too. Until then the analyst answers Hermes with 401.
