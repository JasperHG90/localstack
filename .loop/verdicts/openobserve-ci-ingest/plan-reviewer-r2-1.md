---
type: verdict
title: 'Verdict: openobserve-ci-ingest plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-ci-ingest: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-13T06:01:19+00:00'
slug: openobserve-ci-ingest
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

p1 is resolved. The workflow now names `ollama/glm-5.1` everywhere, and its dispatch input names only the models the key allows. O3's check is now a `workflow_dispatch` run of the pushed ticket branch, counted in OpenObserve, so the real run tests the model name, the CLI version the action installs and how the composite step's env merges. The script is only a stated fallback, and the report must say when it was used. No other risk could break the plan, and it does not need splitting.

## Checked

- How the dispatch run works, against `.github/workflows/claude-ollama.yaml` and `deployments/infrastructure/machine_roles.tf`:
  - The workflow already has `workflow_dispatch` on the default branch, so a dispatch with `--ref <branch>` runs the branch's copy of the file.
  - The `any_ref` role binds `workflow_ref` to `.../claude-ollama.yaml@refs/*` as a glob, so it accepts the branch run and `pull_request_review_comment` refs.
  - The actor gate (`github.actor == 'JasperHG90'`) admits a dispatch by the operator.
- The corrected `any_ref` reason matches the triggers. `issues` and `issue_comment` run on the default branch. `pull_request_review_comment` and branch dispatches are the only events that need a non-main ref.
- The decision record will now state the branch-push exposure (as ADR 0040 does) and that the `nomad-workloads` policy also opens `default/ci/`. These were the two notes from round 1.
- Reachability: `tag:ci` reaches `192.168.2.30:443` (`docs/reference/github-actions.md`). HAProxy routes `bifrost.lab.orangecluster.nl` to Bifrost (`haproxy.hcl:99,113,163`). The `kmctl-ci` key already reaches Bifrost from CI the same way (ADR 0035).
- Key shape: the existing keys in `deployments/applications/services.tf` name Ollama models without a prefix under `provider = "ollama"`, which matches the plan's `glm-5.1` allow-list paired with the `ollama/` prefix on the request.
- Spikes 1 and 2 still answer R1 and R2. Spike 2's one open limit, the composite env merge, is now measured by the live run.
- Facts against prose: P1 to P3, G1 and G2, O1 to O4 with their kinds, needs, fixes and touches agree with the change list. `cli/tests/test_ci_workflow.py` and `cli/tests/test_lab_auth_action.py` exist.

## Findings

- p1: resolved. The model name is `ollama/glm-5.1` throughout, the dispatch input is limited to what the key allows, and O3 is checked by a real `workflow_dispatch` run counted under agent `localstack-claude` and the run's session id.

## Notes

- `cli/tests/test_bifrost_virtual_keys.py` parses key blocks by brace matching and checks provider order per key. A `for_each` key named after its caller may need that test adjusted, and O1's touches do not list it. The build will show this, and it cannot break the plan.
