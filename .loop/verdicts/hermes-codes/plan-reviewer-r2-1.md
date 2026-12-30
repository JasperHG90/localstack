---
type: verdict
title: 'Verdict: hermes-codes plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-codes: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T18:31:15+00:00'
slug: hermes-codes
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The approach holds and the three findings of round 1 are fixed. I found no technical risk that would break the plan. Two facts still differ from what the plan describes: the kind of O4, and the touches of O2. Both are small edits to the facts.

## Checked

- p1 to p3 against the revised plan and `facts.json`.
- The firewall step against `sandbox.yaml.j2`: the file starts by deleting its own table, so `nft -f` replaces the rules, and `sandbox-egress.service` loads the same file at boot, so the change survives a restart. I did not run it on the VM.
- Spike hermes-codes/1, its outcome: it settles R1. The way from the sandbox to port 1936 was not tested there. The live push that O2 names covers it.
- The draft in the worktree, by reading: the proxy, `start.sh`, both jobs, `config.yaml`, ADR 0080 and the node page. It matches the plan. I did not run its tests.
- loopctl's definition of an outcome's kind (`stores/models.py`) and the plan.split question (`judgements/points.py`).
- `loopctl plan lint`: clean.

## Findings

- **p1**: resolved. The Intent has the step, and O1 and O2 name the node page.
- **p2**: resolved.
- **p3**: resolved.
- **p4**: loopctl defines support as an outcome that serves another one. O4 serves none. Set its kind to `behaviour`. If plan.split then asks for a split, either split or record the choice to keep the plan whole with `plan_lint` and `keep_whole`.
- **p5**: add the files of ADR 0066 and ADR 0078 under `.okf/decisions/` to O2's `touches`.

## Notes

- Not a finding: the draft also changes `deployments/applications/services/hermes/SOUL.md`, which tells Hermes about the new push route. The plan does not mention it. Naming it in the prose and in `touches` while editing would be useful.
- Not a finding: O1, O2 and O3 are independent behaviours, as their facts openly say. That is for plan.split or a keep-whole decision.
