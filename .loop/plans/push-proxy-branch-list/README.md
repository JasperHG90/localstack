---
type: plan
title: 'Plan: push-proxy-branch-list'
description: "The branches that Hermes's sandbox may push to are a list in Terraform, which also allows the loop's state by default."
slug: push-proxy-branch-list
schema_version: '2.0'
epic: hermes-macbook
tags:
- plan
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T14:08:01+00:00'
---

# push-proxy-branch-list

Relayed from: none

## Intent

The operator asked on 2027-01-01: "Add loop-state to allowed branches, and make this flexible so that the user can
decide in config which branches are allowed".

`git_push_proxy.py` takes one prefix, `refs/heads/hermes/`, and nothing in Terraform sets it. A new variable of the
applications root, `hermes_push_branches`, holds the list, and the jobspec passes it to the proxy as `GIT_BRANCHES`.

- An entry that ends in `/` allows every ref below it. Any other entry allows that one ref only.
- An entry is a branch name, or a full name that starts with `refs/`.
- The default is `hermes/`, `loop-state` and `refs/loop-landed/`. The last one is there because `loopctl state push`
  sends `loop-state` and every `refs/loop-landed/` ref in one atomic push, so the branch alone would not be enough.
- Terraform refuses an empty list and an entry that is not a ref name.
- The refusal git shows in the sandbox names what is allowed.

Both sandboxes, `hermes-runtime` and `hermes-ship-runtime`, push through this one proxy, so the list holds for both.

ADR 0080 says the proxy must refuse every ref outside `refs/heads/hermes/`. A new draft record supersedes it. It names
the risk: code in a sandbox can now change, overwrite or delete the shared loop state, with its eval signatures and
grants, and no pull request shows it.

Not in this ticket: installing loopctl in the sandbox (`hermes-runs-the-loop`), and deploying the job.

## Problems

- P1: The refs the sandbox may push to are fixed to `hermes/` in the proxy's code, so the loop's state is refused and the operator cannot change it in config.

## Goals

- G1: The operator decides in Terraform which refs Hermes's sandboxes may push to, and the loop's state is among them.

## Outcomes

### O1: The proxy passes a push to exactly the refs that the Terraform list allows
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/variables.tf`, `deployments/applications/services.tf`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/git_push_proxy.py`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`, `cli/tests/test_hermes_git_push.py`, `cli/tests/test_hermes_on_macbook.py`
- checked by: real git pushes through the proxy, allowed and refused, with the default list and with another one
- seen by: operator

## Could invalidate this plan

- none
