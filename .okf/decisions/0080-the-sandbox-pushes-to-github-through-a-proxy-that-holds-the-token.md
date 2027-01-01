---
type: decision
title: "ADR 0080: The sandbox pushes to GitHub through a proxy that holds the token"
description: "Code in Hermes's sandbox pushes hermes/ branches of the operator's public repositories through a proxy on the Mac, which adds the GitHub App token."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T18:26:36Z
status: deprecated
sources:
  - resource: "deployments/applications/services/hermes/git_push_proxy.py"
  - resource: "applications/hermes-runtime/start.sh"
related:
  - /decisions/0064-cluster-agents-get-github-credentials-as-github-app-tokens-minted-by-vault.md
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md
verified:
  - by: human:JasperHG90
    at: 2026-12-30T18:33:01Z
---

# ADR 0080: The sandbox pushes to GitHub through a proxy that holds the token

## Context

Hermes writes code in a sandbox that holds no credential (ADR 0066). It can clone a public
repository and commit there, but it cannot push. Its GitHub tools can write files one API
call at a time, which does not work for a real change.

Hermes has a GitHub App, and Vault mints its token every hour (ADR 0064). That token can
write to every repository of the operator, private ones too. A web page with hidden
instructions could make code in the sandbox use it.

### Who this affects

The operator, who gets branches and pull requests from Hermes. Anyone who writes a Hermes
skill that uses git.

## Decision

A task of the `hermes` job, `git-push-proxy`, takes pushes from the sandbox, adds the App's
token and sends them to GitHub. git in the sandbox sends pushes there through
`pushInsteadOf`.

The token stays outside the sandbox, and the proxy decides what may be pushed. It reads the
branch names from the push itself.

The App's token in the sandbox is simpler, but any code there could then write to all
repositories. A deploy key per repository is still a credential in the sandbox, and it can
write to every branch without a rule. Pushing from Hermes's own task means moving
the commits out of the sandbox and running git beside the tokens.

- The sandbox **MUST NOT** hold a GitHub token.
- The proxy **MUST** refuse a repository of another owner, and one that is not public.
- The proxy **MUST** refuse a push when any ref in it is outside `refs/heads/hermes/`.
- The proxy **MUST NOT** serve clones or fetches.
- The proxy **MUST** listen on the Mac's loopback only.
- The sandbox **MUST** reach only the internet, port 1934 and port 1936 on the Mac.

## Consequences

### What becomes easier

- Hermes can clone, build, commit and push a branch with plain git.
- The operator sees Hermes's work under one branch prefix.

### What becomes harder

- Hermes cannot work with a private repository in the sandbox.
- Signed pushes and tags do not go through.
- One more small program sits between Hermes and GitHub.

### Risks we accept

- Code in the sandbox can overwrite or delete any `hermes/` branch.
- A pushed branch can start a workflow of that repository, with the changed scripts in it.
  GitHub refuses changes to the workflow files themselves, because the App lacks that
  permission. Most Vault roles for CI are also bound to the main branch. Hermes's GitHub
  tools could already do the same.
- What Hermes pushes is public at once.

## Revisit when

- Hermes has to work on a private repository.
- GitHub Apps can limit a token to a branch prefix.

## Corrections

- 2027-01-01: superseded by [ADR 0091](0091-a-terraform-list-says-what-hermes-s-sandboxes-may-push-to.md).
