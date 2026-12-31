---
description: "Give the hourly sync a token, and it builds the board and both of its views."
stale_after: 2027-03-27
sources:
  - resource: .github/workflows/loop-board-sync.yaml
---

# How to set up the loop board

## Introduction

The board shows every loop ticket in two views: Kanban, by stage, and Roadmap,
by Now, Next or Later. The workflow of
[loop-board](https://github.com/JasperHG90/loop-board) builds all of it.
Follow these steps to set it up, and again when the token expires. To rebuild a
board that was closed or deleted, do Step 3 only.

## Prerequisites

- The [GitHub CLI](https://cli.github.com), signed in with write access to this
  repository.

## Directions

### Step 1: Create the token

Open [New personal access token (classic)](https://github.com/settings/tokens/new)
with the account that should own the board. Tick `project` and no other scope. Copy
the token that GitHub shows.

### Step 2: Store the token

Run this and paste the token when it asks:

```bash
gh secret set LOOP_BOARD_TOKEN --repo JasperHG90/localstack
```

`gh secret list` then shows `LOOP_BOARD_TOKEN`.

### Step 3: Run the sync

```bash
gh workflow run loop-board-sync.yaml
gh run watch
```

The first run takes several minutes, because it waits a second between writes.
Its log ends with a line such as `65 of 171 tickets in sync`. The hourly runs add
the rest, or repeat this step until the two numbers match. Your
[projects](https://github.com/JasperHG90?tab=projects) then list
**localstack loop**, with the views Kanban and Roadmap.

## Additional resources

- [Set up the board for another repository](https://github.com/JasperHG90/loop-board#set-up-a-repository)
- [Loop board sync reference](../reference/github-actions.md#loop-board-sync-workflow)
- [Why GitHub mirrors the loop one way](../../.okf/decisions/0073-github-mirrors-the-loop-s-tickets-one-way.md)
