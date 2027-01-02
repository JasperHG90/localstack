---
type: decision
title: "ADR 0091: A Terraform list says what Hermes's sandboxes may push to"
description: "The push proxy passes only the refs listed in hermes_push_branches, which by default also allows the loop's state."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-01T14:10:44Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes/git_push_proxy.py"
  - resource: "deployments/applications/variables.tf"
  - resource: "applications/hermes-runtime/start.sh"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md
  - /decisions/0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md
verified:
  - by: human:JasperHG90
    at: 2027-01-01T14:34:51Z
---

# ADR 0091: A Terraform list says what Hermes's sandboxes may push to

## Context

Hermes's sandboxes push to GitHub through `git-push-proxy`, which holds the token (ADR 0080). The
proxy's code allowed branches under `hermes/` only.

Hermes is going to work loop tickets in its sandbox. The loop keeps its records on the branch
`loop-state`: plans, reviews, eval signatures and grants. `loopctl state push` sends that branch and
every ref under `refs/loop-landed/` in one push, all or nothing. The proxy refused it, so what
Hermes did on a ticket stayed in the sandbox.

### Who this affects

The operator, who chooses the list and merges Hermes's work.

## Decision

The proxy passes a push only when the Terraform variable `hermes_push_branches` allows every ref in
it. The default is `hermes/`, `loop-state` and `refs/loop-landed/`.

Keeping `hermes/` only means that the operator closes each ticket of Hermes by hand. Two fixed
names in the proxy's code would need a code change for the next one. A list for each sandbox needs
two proxies, because both push to one port.

The rest of ADR 0080 stays as it was:

- The sandbox **MUST NOT** hold a GitHub token.
- The proxy **MUST** refuse a repository of another owner, and one that is not public.
- The proxy **MUST** refuse a push when the list does not allow every ref in it.
- The proxy **MUST** refuse every push when the list is empty.
- An entry without a slash at its end **MUST** allow that one name only.
- The proxy **MUST NOT** serve clones or fetches.
- The proxy **MUST** listen on the Mac's loopback only.
- The sandbox of the chats **MUST** reach only the internet, port 1934 and port 1936 on the Mac.
  ADR 0088 has the limits of the second sandbox.

## Consequences

### What becomes easier

- Hermes's work on a ticket reaches the other clones.
- The operator allows or refuses a branch with one line and an apply.

### What becomes harder

- Hermes's work is no longer under one prefix.
- Private repositories and signed pushes still do not work.

### Risks we accept

- Code in a sandbox can change, overwrite or delete the shared loop state, with its eval signatures
  and grants, in every public repository of the operator. No pull request shows it. The proxy does
  not see whether a push is forced. A GitHub rule on `loop-state` against force pushes and deletion
  stops the last two.
- The sandbox that builds GitHub issues has the same list, and the text of an issue can steer it.
- As before: code in a sandbox can overwrite or delete any `hermes/` branch, a pushed branch can start
  a workflow with changed scripts, and what Hermes pushes is public at once.

## Revisit when

- The loop's state changes in a way that no one in the lab did.
- The two sandboxes need different lists.
- GitHub Apps can limit a token to some branches.

## Corrections

- 2027-01-02: the sandbox of the chats also reaches port 3672 on the Mac, forage's
  ([ADR 0095](/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md)).

## Supersedes

- [ADR 0080](0080-the-sandbox-pushes-to-github-through-a-proxy-that-holds-the-token.md): a Terraform list decides which refs pass, and the loop's state is on it.
