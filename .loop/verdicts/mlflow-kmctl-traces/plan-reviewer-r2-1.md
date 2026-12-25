---
type: verdict
title: 'Verdict: mlflow-kmctl-traces plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-kmctl-traces: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:26:01+00:00'
slug: mlflow-kmctl-traces
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are resolved. No new risk could break the plan. The
risks are still settled by spikes 2, 3 and 5, or by the operator (R3 and the
R2 residual). Since round 1 the plan only changed Problems, Goals, Outcomes
and the prose about O3, and it added the Bifrost 403 probe to O2's check.

## Checked

- P2 is accurate. `docs/reference/github-actions.md:117-139` ("Tailnet-only
  callers") holds kmctl's Bifrost steps as a YAML block inside a reference
  page. No Bifrost how-to exists in `docs/how-to/` yet.
- O3 is behaviour, needs nothing, and could ship alone. It fixes P2. The plan
  keeps it in this ticket under g14 (judgements.jsonl entry 6), and the reason
  holds: O2 also has to rewrite that section, because kmctl stops being a
  tailnet-only caller once it gets `vault-role`.
- O1 touches now include `new:.okf/decisions/`, which matches the prose and R2.
- O2's check now includes the 403 probe on the `bifrost` gateway endpoint, so
  G1's "reaches nothing else" is measured.
- facts.json matches the README's Problems, Goals and Outcomes (same
  plan_hash).

## Findings

- p1: resolved. P2, G2 and O3 now carry the Bifrost how-to move.
- p2: resolved. O1 touches `new:.okf/decisions/`.

## Notes

Not findings:

- G2 names two how-tos, but only O3 serves G2. The MLflow how-to is in O2
  under G1. With the ticket kept whole this changes nothing for plan.split.
- Round 1's builder notes still apply: the `rendered` fixture in
  `cli/tests/test_lab_auth_action.py` needs a substitution for
  `vault_policy.ci_mlflow`, and with `token_ttl = 300` the kmctl step that
  mints the token has to run within five minutes of lab-auth.
- When O2 rewrites "Tailnet-only callers", the sentence calling kmctl a
  tailnet-only caller becomes wrong. It should move to the Vault-role section.
