---
description: "Give a GitHub issue the label Hermes, read the draft it sends on Telegram, and post or drop it."
sources:
  - resource: .github/workflows/hermes-event.yaml
  - resource: .github/workflows/hermes.yaml
  - resource: deployments/applications/services/hermes/github_triage.py
  - resource: deployments/applications/services/hermes/config.yaml
---

# How to hand a GitHub issue to Hermes

## Introduction

Put the label `Hermes` on an issue and get a triage: what the issue is about,
what the code says, what is missing, and which labels fit. Hermes sends you the
draft on Telegram. Nothing appears on GitHub until you approve it.

## Prerequisites

- A repository that `JasperHG90` owns, with the GitHub App of Hermes
  [installed](https://github.com/settings/installations).
- An [Environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
  called `lab` in that repository.
- A label called `Hermes` in that repository, with the capital H.
- Your GitHub account `JasperHG90`. A label from anyone else does nothing.

## Directions

### Step 1: Add the workflow to the repository

Do this once for each repository. `localstack` has it already. Put this file at
`.github/workflows/hermes.yaml` on the default branch:

```yaml
name: hermes

on:
  issues:
    types: [labeled]

permissions:
  id-token: write

jobs:
  hermes:
    uses: JasperHG90/localstack/.github/workflows/hermes-event.yaml@main
```

Keep `@main`. The lab refuses the workflow at any other version.

### Step 2: Add the label

Add the label `Hermes` to the issue, on the site or with the `gh` command:

```sh
gh issue edit 12 --repo JasperHG90/localstack --add-label Hermes
```

The `hermes` workflow runs for a few seconds. If it fails, its log says whether
the lab or Hermes refused the event, and you can start the job again. Within a few
minutes Hermes sends a message on Telegram that starts with `Triage of`. If it says
that the triage ended without a draft, or if no message comes after a green job,
remove the label and add it again. Starting a green job again does nothing, because
Hermes already has that event.

### Step 3: Read the draft

The message shows the issue, the labels to add, two commands and the whole
comment as plain text. A long comment comes in more than one message. Anyone can
write an issue, so check the text and every link in it before you approve. The
part of Hermes that writes the draft does not know your memory, mail or chats.

### Step 4: Post or drop the draft

Send the command from the message, with the id that is in it:

```text
/triage approve 1a2b3c4d
```

You should see `Posted draft` and a link to the issue. Hermes posts exactly the
text you read, and adds the labels to the ones that the issue has. To throw the
draft away instead:

```text
/triage drop 1a2b3c4d
```

Use the command, and do not reply to the draft in Telegram. A reply posts
nothing, and it puts the text of the draft in your chat with Hermes, where it can
steer the model.

If GitHub does not confirm the comment or the labels, Hermes says which. Send the
same command again. It does not post a comment that is already there.

## Additional resources

- [ADR 0085](../../.okf/decisions/0085-github-reaches-hermes-through-one-public-path.md):
  why you approve each draft, and the risks.
- [ADR 0087](../../.okf/decisions/0087-github-s-events-reach-hermes-through-lab-auth-and-one-shared-workflow.md):
  how the event gets into the lab.
- [The Hermes event workflow](../reference/github-actions.md#hermes-event-workflow):
  who may start it and what it can reach.
- [Hermes, the agent gateway](../../.okf/components/hermes.md#github-issues): how
  the triage is built.
