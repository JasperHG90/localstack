---
description: "Give the hourly sync a token and group the board by Now, Next and Later."
stale_after: 2027-03-27
sources:
  - resource: scripts/loop_board_sync.py
  - resource: .github/workflows/loop-board-sync.yaml
---

# How to set up the loop board

## Introduction

The board shows every open loop ticket with its stage, epic, priority and
horizon: Now, Next or Later. Follow these steps once, and again when the token
expires or the board is replaced. An hourly workflow does the rest.

## Prerequisites

- A [project](https://github.com/users/JasperHG90/projects/3) on the account
  that owns this repository. For another project, change the number after
  `--project` in `.github/workflows/loop-board-sync.yaml`.
- The [GitHub CLI](https://cli.github.com), signed in with write access to this
  repository.

## Directions

### Step 1: Create the token

Open [New personal access token (classic)](https://github.com/settings/tokens/new)
with the account that owns the project. Tick `project` and no other scope. Copy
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

The first run takes a few minutes, because it waits a second between writes.
Its log ends with the number of open tickets in sync. The project now has the
fields Stage, Epic, Priority and Horizon.

### Step 4: Group the board by Horizon

GitHub's API cannot set this. In the project, open the menu beside the view's
name, set the layout to Board, choose Horizon under **Column by**, and save the
view. The tickets now stand under Now, Next and Later. Closed tickets have no
horizon.

## Additional resources

- [Loop board sync reference](../reference/github-actions.md#loop-board-sync-workflow)
- [Why GitHub mirrors the loop one way](../../.okf/decisions/0073-github-mirrors-the-loop-s-tickets-one-way.md)
