---
type: verdict
title: 'Verdict: push-proxy-branch-list plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of push-proxy-branch-list: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T14:09:12+00:00'
slug: push-proxy-branch-list
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No risk found that could invalidate the plan. The approach fits the code, and the claim about `loopctl state push` is right.

## Checked

By reading code and listing remote refs. No push was run.

- `state push` claim: `push()` in loopctl's `statesync.py` runs one `git push --atomic --porcelain` with `refs/heads/loop-state:refs/heads/loop-state` and `refs/loop-landed/*:refs/loop-landed/*`. git sends commands only for refs the remote lacks or holds at another commit, so a push with no new landed ref names `loop-state` alone. With a new landed ref, allowing only the branch would refuse the whole push. Both default entries are needed.
- Proxy: `check_refs` reads full ref names from every command and refuses the push if one is outside the prefix. Matching against a list, with prefix and exact entries, is a local change there. `COMMAND` already accepts refs outside `refs/heads/`.
- GitHub: origin already holds `loop-state` and many `refs/loop-landed/` refs, so it accepts that namespace. The only repository ruleset is `protect-main`.
- Wiring: the proxy reads `GIT_BRANCHES` and the jobspec does not set it. `nomad_job.hermes` already passes a joined list variable, `hermes_a2a_callers`, with validation. Both runtimes get the same proxy address.
- Workflows: `loop-state` holds no workflow file, so a push there starts none.
- Scope and facts: one problem and one outcome, which match the operator's ask. The plan names the accepted risk, which the operator was told before asking.

## Findings

None.

## Notes

None of these can break the plan.

- `touches` leaves out the new decision record and ADR 0080, which the prose says is superseded. With one outcome this cannot change a split. ADR 0088 also speaks of a `hermes/` branch and may need a dated correction.
- For `hermes-runs-the-loop`: this repository lands in PR mode, and `loopctl ticket land` pushes to `land/SLUG` by default. The default list refuses that, so that ticket must choose a landing prefix under `hermes/` or add `land/`.
- The list applies to every public repository of the operator, so the new record should state the loop-state risk for all of them.
