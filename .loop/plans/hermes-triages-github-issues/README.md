---
type: plan
title: 'Plan: hermes-triages-github-issues'
description: "The label Hermes on an issue in any of the operator's repositories gives a triage draft on Telegram, and Hermes posts it only after approval."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:31:42+00:00'
slug: hermes-triages-github-issues
epic: null
depends_on: [alerts-trigger-diagnosis]
priority: null
schema_version: '2.0'
---

# hermes-triages-github-issues

Relayed from: none

## Intent

The operator adds the label `Hermes` to an issue in any of their repositories. Hermes reads the
issue, and the operator gets a draft on Telegram: a comment and the labels to add. Nothing appears
on GitHub until the operator approves that draft.

The trigger is the webhook of the GitHub App that Hermes already has (ADR 0064). An App has one
webhook URL, and GitHub posts the signed events of every repository the App is installed on to it.
So no repository needs a workflow file or a Vault role, and a new one works without a change here.
Rejected: a GitHub Actions workflow, which every repository would need a copy of, and NATS, which
has no login and adds a subscriber to run while Hermes already has a webhook server.

GitHub has to reach the lab for this, and today nothing in the lab is public. Tailscale Funnel on
firebat, the one node in the tailnet, publishes one path on port 8443, because HAProxy has 443. It
leads through agentgateway to a new webhook route of Hermes, next to the maintainer's (ADR 0075).
Funnel also passes on what is below that path, so agentgateway's exact match, for POST only, is
what keeps the rest closed (spike:hermes-triages-github-issues/2). This is the lab's first public
endpoint, so the ticket writes a decision record. It also says that the certificate puts firebat's
tailnet name in public logs.

Before 1.98.9, and in 1.100.0, one request from anyone can keep a core of the Funnel node busy for
good. Firebat runs the control plane, and our role never upgrades Tailscale. So the role refuses to
turn Funnel on unless the version is 1.98.9, 1.98.10, or 1.102.0 or later, and upgrades firebat
first when it has to.

The route has a secret of its own and pins GitHub's signature scheme. It takes only `issues` events
where the action is `labeled`, the label is exactly `Hermes`, the sender is the operator and
`issue.number` exists, because GitHub does not sign the event's name. Events of every repository
count towards the route's limit of 30 a minute, so the limit goes up. A replayed event does not run
twice (spike:hermes-triages-github-issues/1). An event that Hermes misses while it is down is lost
until the operator removes the label and adds it again.

Anyone can write an issue in a public repository, so its text is hostile input. Two things follow:

- The run that reads the issue can do nothing but read that repository and hand in a draft. The
  route names its toolsets, and a plugin with the `pre_tool_call` hook, as `mac_tools_guard` has,
  allows the few tools it names and refuses every other. Without the hook the run would also get
  the tools of our own plugins, such as `ask_diagnostician`, which reads private logs, and could
  make a cron job, which runs outside the hook. The hook also refuses a read of another repository,
  because the App reaches private ones. The repository and the issue's number come from the signed
  event and never from the model. The issue's text is not in the route's prompt.
- The draft does not go into the Telegram chat's history, where it would count as the operator's
  words (ADR 0075). A reply to the draft's message would still quote it there, so the how-to says
  to use the command.

Hermes refuses every approval question in a webhook run, because nobody is there to answer. So
`approvals.tools`, which ADR 0082 uses, does not work here. The plugin does it instead: it keeps the
draft on disk, sends all of it to Telegram with an id, and gives the operator a command that
approves or drops that id. The command checks who sent it. On approval, code posts the kept text. No
model runs between the approval and the post. The draft goes out as plain text with a maximum
length, because Telegram's Markdown hides where a link leads. So what the operator read is what
GitHub gets (spike:hermes-triages-github-issues/3).

The operator's approval is the consent. The proposal for on-behalf-of tokens
(`.okf/proposals/agents-acting-on-behalf-of-a-person-through-vault.md`) is not needed: GitHub does
not read Vault's tokens, and Hermes comments as its own App.

The operator has two steps by hand: allowing Funnel and HTTPS certificates in the tailnet, and
turning on the webhook and the `issues` event in the App's settings.

It works when a label on a test issue gives a draft on Telegram, an approval puts exactly that
comment and those labels on the issue, a drop leaves the issue as it was, and the label removed and
added again gives a second draft.

Left out: Hermes building the ticket after triage, which is the next step and waits for the loop
integration that another agent is building.

## Problems

- P1: Hermes learns of a GitHub issue only when the operator tells it in a chat.

## Goals

- G1: The operator hands an issue in any repository to Hermes with one label, and decides what Hermes posts.

## Outcomes

### O1: The label `Hermes` gives a triage draft on Telegram, and only an approved draft is posted to the issue
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `new:deployments/applications/services/hermes/github_triage.py`, `new:cli/tests/test_hermes_github_triage.py`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services.tf`, `.okf/components/hermes.md`, `new:docs/how-to/hand-a-github-issue-to-hermes.md`
- checked by: tests of the plugin against a made-up GitHub and Telegram, and a test issue after the deploy
- seen by: operator

### O2: GitHub's signed events for the App reach Hermes's triage route, and nothing else in the lab is public
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/roles/tailscale/tasks/main.yml`, `bootstrap/playbooks/configure_tailscale.yml`, `deployments/applications/services/agentgateway/gateway.yaml`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/secrets.tf`, `scripts/github_app_manifest.json`, `docs/reference/edge-routes.md`, `new:.okf/decisions/0083-github-reaches-hermes-through-one-public-path.md`
- checked by: tests of the route's filters and secret and of the role's version check, and requests from outside the tailnet to that path, to paths below it and to others
- seen by: nobody

### O3: A triage run can only read the issue's own repository and hand in a draft
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/hermes/github_triage.py`, `new:cli/tests/test_hermes_github_triage.py`, `deployments/applications/services/hermes/config.yaml`
- checked by: tests that the hook refuses every tool it does not name, cron jobs and subagents among them, and a read of another repository
- seen by: nobody

## Could invalidate this plan

- R1: Tailscale Funnel on firebat cannot publish one exact path that leads to agentgateway on radxa, or it opens other paths too. Settled by spike:hermes-triages-github-issues/2.
- R2: In Hermes 1.1.2 a plugin cannot do its three parts: refuse tools by session in a webhook run, send a draft to Telegram without adding it to the chat's history, and answer a Telegram command from code without a model. Settled by spike:hermes-triages-github-issues/3.
- R3: A webhook route in Hermes 1.1.2 cannot filter on the action, the label and the sender of a GitHub event, or does not refuse one with a wrong signature. Settled by spike:hermes-triages-github-issues/1.
