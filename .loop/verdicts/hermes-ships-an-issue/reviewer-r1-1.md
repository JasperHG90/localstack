---
type: verdict
title: 'Verdict: hermes-ships-an-issue reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-ships-an-issue: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:59:58+00:00'
slug: hermes-ships-an-issue
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The isolation holds up: the guard, the `tool_call` wrapper, the profile, the firewall and the operator check do what the plan says. Following a pull request does not yet. Two cases drop an event without a word to the operator (f1, f2), and both reproduce with the ticket's own made-up GitHub. They must be fixed and come back.

## Checked

- `gate_stamp`: green, fingerprint b3b7eada0cdc, both gates and r1 to r14.
- Read in full: `github_ship.py`, `github_triage.py`, `ship_profile.yaml`, `hermes-ship-runtime.hcl`, `sandbox.yaml.j2`, both test files, the how-to and ADR 0088. Read the other diffs.
- Rows r1 to r14: I read each test against its `fails_when`, and each asserts it. r8 does not try two runs of one name on one commit (f2). r14 ends every run through the tool, so it misses f1.
- Hermes 1.1.2 source. Plugin commands run on an executor thread, so posting to the own webhook does not block the gateway. The `github` signature makes the body the delivery id. A text field is put in the prompt whole. The ssh control socket's name includes the port, and environments are keyed by profile and session, so the two sandboxes do not mix. File sync reads the profile's own home.
- Firewall by reading: `ship0` gets port 1936 and public IPv4 only, `docker0` cannot reach it, and the input chain drops new connections. I did not load the rules.
- Probe tests in a throwaway copy of the worktree, now deleted. Failed: a follow-up run that dies after a comment, the same after a failed check, a pass that hides a failure, and two lost Telegram messages. Passed: the thread starts once with the argv `hermes gateway run`.
- Not checked: anything live, such as Nomad on the network `ship` with a published port.
- No checklist lines were printed.

## Findings

- **f1** (bug, blocking). `follow()` writes `seen` and `tries` when it queues the run. If that run fails, runs out of turns, or is given up after three hours, `finish()` sets `idle` and says nothing, because it only tells when `pr` is NULL. To reproduce: open the pull request, `write("Please fix.")`, `look()`, `begin()`, `end(completed=False, failed=True)`, `look()` twice. There is one start and no message. The same happens with a failed check: the commit does not change, so `last != commit` is false for good. The plan says "A run that ends without one is told to the operator", and the how-to promises three tries and then a message. At least tell the operator, with the link, when such a run ends with `handed = 0`.
- **f2** (bug, blocking). `{run["name"]: run ...}` sorted by id keeps the last run. A re-run keeps its id, so two ids of one name are mostly two triggers. The `pull_request` run tests the merge with the default branch and can fail while the `push` run passes. To reproduce: `check("failure", "c1")`, `check("success", "c1")`, `look()` gives no start. Row r8 wants one. `localstack` itself runs `push` on main only, but the how-to invites other repositories. Keep the latest run per workflow and event, and count a name as failed when any of these failed.
- **f3** (bug, not blocking). In `follow()`, `finish()` and `start_or_tell()` the state is saved first and `tell_operator` runs once. With Telegram answering 500 at the fourth failure, later looks never send the message.
- **f4** (test-strength, not blocking). I replaced the line that starts the thread with `pass`, and only a test that needs `.git`, which my copy lacked, failed. A test that sets `sys.argv` and calls `register` twice would do.
- **f5** (docs, not blocking). Say "after three tries in a row for the same check" in both places. The how-to's sentence also says it twice: "After it failed three times in a row, Hermes stops after three tries".

## Notes

- An interrupted run that Hermes does not resume holds its pull request for three hours. The fix for f1 would then at least tell the operator.
- ADR 0088 names the risk that a steered run pushes to any `hermes/` branch and starts workflows. That matches ADR 0080.
