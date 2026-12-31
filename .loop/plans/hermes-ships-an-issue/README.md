---
type: plan
title: 'Plan: hermes-ships-an-issue'
description: "The label Hermes on an issue ends in a pull request from Hermes, which follows CI and review comments until the operator merges or closes it."
slug: hermes-ships-an-issue
schema_version: '2.0'
status: draft
epic: null
depends_on: [triage-label-through-lab-auth, hermes-codes]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:13:13+00:00'
---

# hermes-ships-an-issue

Relayed from: none

## Intent

The operator asked for this on 2026-12-31 in the style of Claude Ship, and confirmed these steps:

1. They add the label `Hermes` to an issue.
2. Hermes reads the issue and the code, and makes a plan.
3. Hermes builds the change in its sandbox on a `hermes/` branch, runs the checks and opens a pull
   request.
4. Hermes keeps working on that pull request: it fixes failed CI and acts on the comments, until the
   operator merges or closes it. Hermes never merges.

Assumed, because the operator did not answer it: the build starts after they approve the plan on
Telegram. The triage's draft gets a second command, `/triage build ID`, beside `approve`, which only
posts it. `build` posts the draft, unless `approve` already did, and starts a run in a third Hermes
profile. The run gets a shell, the text that the operator approved, the repository and the number.

**What a stranger can do.** Strangers can write issues. The plugin never hands the run an issue's text,
or a comment of anyone but the operator. But a shell with internet can look up a public issue, and the
approved plan is a model's text about one. So the run may be steered, and the design limits what that
costs. It gets a second sandbox of its own: the same image, a disk of its own, and a network that
reaches the internet and the git push proxy, and nothing else on the Mac or the LAN. OpenViking, the
main sandbox's files and every token are out of reach. What is left is what ADR 0080 accepted: it can
write to `hermes/` branches, which are public.

**Starting a run.** The plugin posts to a webhook route on Hermes's own loopback, signed with a key of
its own, with an id in each body, because Hermes drops a body that it has seen. A guard limits the run
as it does the triage: the shell and files of its sandbox, file reads in its own repository, and the
plugin's tool. The branch is always `hermes/issue-N`. When the run has pushed it, the tool opens the
pull request with the repository, number and branch from the store. A run that ends without one is told
to the operator.

**Following a pull request.** The plugin asks GitHub about the open pull requests that Hermes opened:
failed workflow runs on the last commit, and new comments and reviews of the operator. The number of
questions grows with Hermes's open pull requests and not with the repositories, and the lab needs no
other way in. Only the gateway asks, because the dashboard loads the same plugins. One run at a time
works on a pull request. What arrives meanwhile waits, and a run that did not start is tried again at
the next look. After three runs in a row for a failed check of the same name Hermes stops and tells the
operator. A pass, or a comment of the operator, sets the count back.

**The rule this changes.** ADR 0085 says that nothing reaches GitHub before the operator approved that
exact text. The commits, the pull request's text and Hermes's answers there go out unread, because the
operator asked for that. A new decision record replaces the rule for those, and says what the second
sandbox is for. The triage's comment keeps the rule.

Left out: private repositories, because the push proxy refuses them (ADR 0080), changes to workflow
files, because the App may not write them, and the loop harness, which needs a terminal that is local
to Hermes (ADR 0066). For a private repository Hermes says so on Telegram and keeps the draft.

## Problems

- P1: Hermes answers an issue with a comment, and the operator still has to do the work.
- P2: A pull request from Hermes would stop at its first failed check or comment.

## Goals

- G1: An issue with the label becomes a pull request that is ready to merge.

## Outcomes

### O1: An approved plan becomes a pull request from the sandbox
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/github_triage.py`, `new:deployments/applications/services/hermes/github_ship.py`, `new:deployments/applications/services/hermes/ship_profile.yaml`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes-runtime.hcl`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `applications/hermes-runtime/start.sh`, `bootstrap/roles/macos_node/templates/sandbox.yaml.j2`, `new:.okf/decisions/0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md`
- checked by: tests of the command, the guard and the tool that opens the pull request, and a live issue in localstack
- seen by: operator

### O2: Hermes acts on failed checks and the operator's comments until the pull request is merged or closed
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:deployments/applications/services/hermes/github_ship.py`
- checked by: tests with a made-up GitHub, and one live comment that leads to a new commit and an answer
- seen by: operator

## Could invalidate this plan

- R1: A run in a profile of its own may get its shell on the Mac itself and not in the sandbox, because
  the terminal's settings can belong to the whole process. The triage profile's cron turn had one.
  Settled by spike:hermes-ships-an-issue/1: with the whole `terminal:` section in the profile's own
  file, the shell, the file tools and `execute_code` all ran over ssh, and wrong settings failed
  closed. Without the section they ran on Hermes's machine. So `ship_profile.yaml` has the section, and
  the guard refuses every tool while `terminal_env("TERMINAL_ENV", "local")` is not `ssh`. Runs share
  the sandbox's files, so each pull request gets a work folder of its own.
- R2: The model that Hermes uses may not finish a small change alone: clone, edit, test, commit and
  push from the sandbox within one run.
  Settled by spike:hermes-ships-an-issue/2: the live Hermes did all of it for a small change in 88
  seconds, and the diff was right. The sandbox has no terraform, so the checks on GitHub are the judge.
- R3: The run that builds a stranger's issue may not be separable from OpenViking and from the main
  sandbox's files, because the VM's firewall knows only one network.
  Settled by spike:hermes-ships-an-issue/3: a second container on a fenced network of its own reached
  the internet and the push proxy and nothing else. The fence has to be loaded before the network is
  made, and the start script has to write a nameserver.
