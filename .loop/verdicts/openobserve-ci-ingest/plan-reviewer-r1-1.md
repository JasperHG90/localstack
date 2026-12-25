---
type: verdict
title: 'Verdict: openobserve-ci-ingest plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-ci-ingest: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-13T05:59:18+00:00'
slug: openobserve-ci-ingest
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The premise holds. CI agents can be traced through Bifrost alone, the same way the laptop's Claude Code shows up as `jasper-laptop-cc`. Both cited spikes answer their risks. One gap could still break the outcome the operator sees: nothing in the plan runs the workflow itself. The workflow's bare `glm-5.1` model name would fail at Bifrost's `/anthropic` route even after the plan's script check passes (p1). Nothing else could break the plan, and it does not need splitting.

## Checked

- Premise, against the code:
  - `deployments/applications/openobserve/gen_ai/agent_mapping.json` reads the agent only from `bifrost.virtual_key.name`. It names a field, never a key, so a new key `localstack-claude` becomes a new agent with no change to the mapping.
  - `.okf/components/openobserve.md` (Agents and sessions) confirms the traceloop session header is copied onto the chat span and read into `gen_ai_conversation_id`. It also confirms the Alloy copy of `session.id` skips a root that carries the wrapper's header, so CI runs that send the header are not counted twice.
  - `scripts/claude_bifrost_session.sh` uses the same `ANTHROPIC_CUSTOM_HEADERS` mechanism the action will use.
- Spike 1: its README, stdout and run.json. Claude Code 2.1.346 in `-p` mode sent only `ollama/glm-5.1`, with a bearer token and the session header, both with and without the pins. This settles R1 within its stated limits.
- Spike 2: a source read of claude-code-action `bbf0250c` and Bifrost v2.7.0.
  - The action passes the env through.
  - It needs `ANTHROPIC_API_KEY`, and the plan now exports it.
  - Its classifier reads only the key given as an input, and the plan handles that.
  - Bifrost accepts an `sk-bf-` key as a Bearer token. This settles R2.
  - Its open limit (how the composite step's env merges) is folded into p1.
- Lab-auth rules:
  - `cli/tests/test_lab_auth_action.py` bans `pull_request` and `pull_request_target`, and the plan drops `pull_request`.
  - The test pins `token_policies == ["default", *ov_sync]` and renders the role body by text substitution. The plan lists the test in O1's touches, so building it will show the edit.
  - The `any_ref` glob (`@refs/*`) matches the `issues`, `issue_comment` and `pull_request_review_comment` refs.
  - The `lab` Environment has no branch policy, as ADR 0027 records.
- Cross-root ordering: the infrastructure policy only reads a path, and the applications root writes the secret there. Either can apply first without breaking, because a policy on an empty path and an unread secret are both harmless.
- Bifrost keys and catalog: the key resources in `deployments/applications/services.tf` and `cli/tests/test_bifrost_virtual_keys.py`. `glm-5.1` is in the catalog and answers text, per the openviking key comment.
- Facts against prose: P1, P2, P3, O1 to O4, their needs and touches. No mismatch that would mislead plan.split.

## Findings

- p1: O3's check runs a script, never the workflow. The workflow sends `--model glm-5.1` with no `ollama/` prefix, and the action pins the haiku/small-fast models to the same bare input. Bifrost's anthropic route would send that to an anthropic provider the lab does not have, so the operator-visible outcome fails while every planned check passes. The CLI version the action installs, and spike 2's open question about how the composite step's env merges, are also proven only by a real run. Name the model `ollama/glm-5.1` throughout, limit the dispatch input to what the key allows, and add a `workflow_dispatch` run counted in OpenObserve to O3's check. The any_ref role permits that run from the branch.

## Notes

- The plan says `any_ref` is needed "because it runs on pull request and issue events". The `issues` and `issue_comment` events run on the default branch. Once `pull_request` is dropped, only `pull_request_review_comment` and branch dispatches need a non-main ref. Under any_ref, a same-repo pull request branch's copy of the workflow can read the key when the operator comments. Fork pull requests get no OIDC token. That matches the exposure ADR 0040 accepted ("anyone who can push"), and the key reaches one model, so I do not raise it as a finding. The decision record should state it, or the workflow could drop `pull_request_review_comment` and bind `refs/heads/main`.
- The `nomad-workloads` policy lets a job read `default/<job_id>/*`. A Nomad job ever named `ci` could read every CI key under `default/ci/`. No such job exists today.
