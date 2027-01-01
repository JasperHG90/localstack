---
description: "Give a GitHub issue the label Hermes, approve the plan on Telegram, and get a pull request that Hermes keeps working on."
sources:
  - resource: .github/workflows/hermes-event.yaml
  - resource: .github/workflows/hermes.yaml
  - resource: deployments/applications/services/hermes/github_triage.py
  - resource: deployments/applications/services/hermes/github_ship.py
  - resource: deployments/applications/services/hermes/config.yaml
---

# How to hand a GitHub issue to Hermes

## Introduction

Put the label `Hermes` on an issue and get a pull request. Hermes reads the issue
and the code, and sends you a plan on Telegram. After you approve it, Hermes builds
it and opens the pull request. It then fixes failed checks and acts on your comments
until you merge or close it. Hermes never merges.

## Prerequisites

- A repository that `JasperHG90` owns, with the GitHub App of Hermes
  [installed](https://github.com/settings/installations).
- An [Environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
  called `lab` in that repository.
- A label called `Hermes` in that repository, with the capital H.
- Your GitHub account `JasperHG90`. A label from anyone else does nothing.
- For a build, a public repository. In a private one Hermes can only post the plan.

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

The message shows the issue, the labels to add and the whole
comment as plain text. A long comment comes in more than one message. Anyone can
write an issue, so check the text and every link in it before you approve. The
part of Hermes that writes the draft does not know your memory, mail or chats.

### Step 4: Build, post or drop the draft

Tap a button under the last message of the draft:

- `Build it` posts exactly the text you read on the issue, and builds it. You
  should see `Hermes builds` and the issue. When the pull request is open, you get
  its link. If the build ends without one, Hermes says so.
- `Only post it` posts the text and builds nothing. You should see `Posted draft`
  and a link to the issue. `Build it` stays under the draft, for later.
- `Drop it` throws the draft away. You should see `Dropped draft`.

The buttons go away when nothing is left to decide. If a button does not work, send
the command with the draft's id, which is at the top of the draft:

```text
/triage build 1a2b3c4d
/triage approve 1a2b3c4d
/triage drop 1a2b3c4d
```

Use the buttons, and do not reply to the draft in Telegram. A reply posts nothing,
and it puts the text of the draft in your chat with Hermes, where it can steer the
model.

If GitHub does not confirm the comment or the labels, Hermes says which. Tap
the button again. It does not post a comment that is already there.

### Step 5: Review the pull request

Read the pull request as you read anyone's. Hermes works in public: what it writes
there is not shown to you first. It looks once a minute and goes on when:

- there is a failed check on its last commit. If the check still fails, Hermes
  stops after three tries and tells you on Telegram.
- there is a merge conflict. Hermes merges the base branch into the pull request's
  branch, and also stops after three tries.
- you write a comment, a review or a comment on a line. Only your own comments and
  reviews count. Hermes does not get what others write. You should see 👀 on yours
  within about a minute. If Hermes is busy on that pull request, it takes up your
  comment after that work.

If a run ends without an answer, you get a message. Write a comment to try again.

Merge or close the pull request when you are done. That ends the work.

## Additional resources

- [ADR 0085](../../.okf/decisions/0085-github-reaches-hermes-through-one-public-path.md):
  why you approve each draft, and the risks.
- [ADR 0087](../../.okf/decisions/0087-github-s-events-reach-hermes-through-lab-auth-and-one-shared-workflow.md):
  how the event gets into the lab.
- [The Hermes event workflow](../reference/github-actions.md#hermes-event-workflow):
  who may start it and what it can reach.
- [ADR 0088](../../.okf/decisions/0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md):
  why a build has a sandbox of its own, and what it can still do.
- [Hermes, the agent gateway](../../.okf/components/hermes.md#github-issues): how
  the triage is built.
