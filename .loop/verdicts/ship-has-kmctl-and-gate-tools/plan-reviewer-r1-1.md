---
type: verdict
title: 'Verdict: ship-has-kmctl-and-gate-tools plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ship-has-kmctl-and-gate-tools: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T19:17:20+00:00'
slug: ship-has-kmctl-and-gate-tools
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and R1 is settled by its spike. Two things around decision records need a decision in the plan before the build: what the follow-up does with the CI failure that each draft record causes, and what "cannot accept a record" means when ship has a shell.

## Checked

- R1: read the spike's outcome, output and scripts. Both gates ran under gVisor in the live ship sandbox. The evidence answers the risk. The replacement commits are on main and hold the same `.okf/log.md` blobs as the old ones.
- Code: read `ship_profile.yaml`, `github_ship.py`, `permits` in `github_triage.py`, the route `github-ship` and the MCP servers in `config.yaml`, the `config` task in `hermes.hcl`, `SOUL.md`, the role's sources, the Dockerfile, `ci.yaml`, and the tests that assert today's state.
- Hermes 1.1.2 source at the pinned commit: MCP servers are keyed by profile, so ship can have a server the main profile lacks.
- kmctl 1.5.0 at the pinned commit, run on a scratch clone of this repository, which pins 1.2.0. The command has no `new`, so the MCP server is needed as the plan says. `new` over MCP gives a one-line index change, and 1.2.0 accepts it.
- The same clone: a filled draft passes `kmctl check` and fails `kmctl check --no-drafts`. `kmctl accept 95 --by human:probe` from the shell then made it stable with a verified entry.
- Not run: the follow-up loop against a real pull request with a draft record. p1 comes from reading the code and the workflow.

## Findings

**p1: a draft record sets off the follow-up.** `open_pull_request` sends no `draft` field, so the pull request opens ready for review. The job `knowledge` in `.github/workflows/ci.yaml` fails a ready pull request on each draft decision it adds (kmctl's action defaults to `fail-when-ready`). `follow` treats the failed workflow `ci` as something to repair and queues a run with the end of the log. That log says the record is still a draft, and names `kmctl accept N` or deleting it as the ways out. So the normal good result of O1 starts a run that can only do nothing, accept the record for the operator, or delete it. Each new commit that still fails uses one of the three tries. Other failures of `ci` share the same name, so their tries are used up too. The plan has to choose: for example, leave a failure that is only about draft records to the operator, or tell a later run to leave it alone and say so in its answer. Opening a draft pull request is another way, but it changes what the operator sees.

**p2: "cannot accept" is not what the guard gives.** The guard sees tool names, and ship has `terminal`. I ran the command and it accepted a record under an invented name. `permits` also passes `new` with any arguments, and `draft: false` writes a stable record. Either the outcome says what is true (the run is told not to accept, the tool is refused, and the operator's merge is the boundary), with the guard refusing `draft: false`, or code checks the branch for accepted records before the pull request opens. As written, an eval from O1 would promise more than the build gives.

## Notes

Build notes, not findings:

- `check` with `fix: true` at 1.5.0 rewrites seven old decision records and the index in this repository, which pins 1.2.0. Tell ship to run the tool without `fix`, and to use the clone's own pinned command or hook for index fixes.
- `SOUL.md` also says the sandbox has no Terraform or Nomad, so the main agent cannot commit in this repository. O3 makes that false until `ship-runs-the-loop` lands. O3's touches do not list the file.
- Hermes caps a foreground command at 600 s and moves a longer one to the background. Pytest took 742 s, so the prompt should say to run it in the background and wait. Both gates take about 19 minutes of a run's three hours.
- The gates also need `.ssh/id_rsa` as a placeholder and `NOMAD_ADDR`, as in `ci.yaml` and the spike. Keep `TMPDIR` at its default.
- The route `github-ship` lists its toolsets, so `kmctl` has to be added there as well as in the profile.
- Tests to turn round: most of `test_hermes_kmctl.py`, the image tag in `test_hermes_runtime.py`, and the kmctl lines in `test_hermes_on_macbook.py` and `test_hermes_asks_diagnostician.py`.
- `hermes-hands-code-to-ship` changes `github_ship.py`, `SOUL.md` and the component page too, so start from its merge.
