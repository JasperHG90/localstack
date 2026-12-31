---
type: verdict
title: 'Verdict: triage-label-through-lab-auth reviewer round 2'
description: 'reviewer verdict for round 2 of triage-label-through-lab-auth: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T20:47:29+00:00'
slug: triage-label-through-lab-auth
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All six findings are fixed, and I found nothing that the fixes broke. The change can be committed.

## Checked

- **Gates.** I ran `gate_stamp` again: green on fingerprint 101be7ff, with `pre_commit`, `cli_tests` and r1 to r8 at exit 0. `kmctl check` passes too.
- **The fixes.** I read the current text at each finding's place, and the staged diff of `hermes.md`. I had no copy of round 1's tree to diff against, so I compared with what I read in round 1. The staged file list has only two new files, `action.yml` and the action's README, both from f3.
- **The action.** Only the description of `vault-role` changed in the part of `action.yml` I read, and `test_action_shape` still passes.

## Findings

- **f1**: resolved. The comment now says Python reads the secret from Vault itself.
- **f2**: resolved. The risk now says that a holder of the key with a way into the tailnet can forge the label, and that the operator's approval still protects GitHub. The record says the path was never opened.
- **f3**: resolved in `action.yml`, the action's README and the reference table.
- **f4**: resolved. The comment now says only that dropped events count, which holds for every route, and the heading is "the path through the gateway".
- **f5**: resolved. The page says to remove the label and add it again, and why starting a green job again does nothing.
- **f6**: resolved. `hermes.md` and ADR 0087 name the workflow in `sources`, and both lines are wrapped.

## Notes

- ADR 0087 says someone who can change `main` gets the key "if the operator then adds a label". A changed workflow on `main` could use another trigger, so another action by the operator, such as a push, would do as well. The risk is the same one, and this asks for no change.
- The live label in two repositories still has to prove the call across repositories, the Vault login and a right signature.
