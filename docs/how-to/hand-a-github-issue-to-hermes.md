---
description: "Give a GitHub issue the label Hermes, read the draft it sends on Telegram, and post or drop it."
sources:
  - resource: deployments/applications/services/hermes/github_triage.py
  - resource: deployments/applications/services/hermes/config.yaml
---

# How to hand a GitHub issue to Hermes

## Introduction

Put the label `Hermes` on an issue and get a triage: what the issue is about,
what the code says, what is missing, and which labels fit. Hermes sends you the
draft on Telegram. Nothing appears on GitHub until you approve it.

## Prerequisites

- The triage, [turned on](turn-on-github-triage.md) once for the lab.
- An issue in a repository where the GitHub App of Hermes is installed.
- A label called `Hermes` in that repository, with the capital H.
- Your GitHub account `JasperHG90`. A label from anyone else does nothing.

## Directions

### Step 1: Add the label

Add the label `Hermes` to the issue, on the site or with the `gh` command:

```sh
gh issue edit 12 --repo JasperHG90/localstack --add-label Hermes
```

Within a few minutes Hermes sends a message on Telegram that starts with
`Triage of`. If it says that the triage ended without a draft, or if no message
comes, remove the label and add it again. GitHub does not send a missed event
again.

### Step 2: Read the draft

The message shows the issue, the labels to add, two commands and the whole
comment as plain text. A long comment comes in more than one message. Anyone can
write an issue, so check the text and every link in it before you approve. The
part of Hermes that writes the draft does not know your memory, mail or chats.

### Step 3: Post or drop the draft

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
  why it works this way, and the risks.
- [Hermes, the agent gateway](../../.okf/components/hermes.md#github-issues): how
  the triage is built.
