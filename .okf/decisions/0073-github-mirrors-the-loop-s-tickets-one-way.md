---
type: decision
title: "ADR 0073: GitHub mirrors the loop's tickets one way"
description: "An hourly workflow copies the open loop tickets to GitHub issues and a private Projects board, and nothing on GitHub changes the loop."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-27T06:08:00Z
status: stable
sources:
  - resource: "scripts/loop_board_sync.py"
  - resource: ".github/workflows/loop-board-sync.yaml"
related: []
verified:
  - by: human:JasperHG90
    at: 2026-12-27T09:14:48Z
---

# ADR 0073: GitHub mirrors the loop's tickets one way

## Context

The loop keeps its tickets in JSON on the `loop-state` branch and on the
operator's machine. Only `loopctl` shows them in a readable form. The operator
wants to see the open work, and the order it can be done in, on GitHub.

### Who this affects

Whoever runs the loop, and anyone who reads this repository's issues.

## Decision

A workflow on `main` runs every hour and copies the open tickets to issues and
to one private Projects board. The loop stays the only source, so a ticket has
one state and no edit on GitHub can skip the loop's checks.

- The sync **MUST NOT** write to `loop-state`.
- The sync **MUST** change only issues that its own bot account opened and that
  carry its marker. Anyone can open an issue here with a copied marker.
- An issue **MUST NOT** hold the plan's text, only its one-sentence description
  and a link.
- `LOOP_BOARD_TOKEN` **MUST** have the `project` scope and no other. GitHub does
  not let `GITHUB_TOKEN` reach a project.
- The workflow **MUST NOT** run on `pull_request` or `pull_request_target`,
  where code nobody has reviewed could run beside that token.

Rejected:

- **Sync from the operator's machine.** It would be fresher, but it runs only
  when that machine does.
- **Draft cards without issues.** They keep tickets off the public issue list,
  but GitHub's "blocked by" links need issues.
- **GitHub's roadmap view.** It places items by date, and tickets have none. The
  Horizon field says Now, Next or Later instead.

## Consequences

### What becomes easier

- The open tickets, their stage and their blockers are on one page.
- Other issues can link to a ticket.

### What becomes harder

- A change to a ticket has to go through `loopctl`. The next run overwrites an
  edit made on GitHub.
- A new stage in `loopctl` needs a new option in the board's Stage field.

### Risks we accept

- Ticket names and descriptions are public issues. The `loop-state` branch
  already made them public.
- The board trails the loop by up to an hour, and by longer when `loop-state`
  has not been pushed.
- GitHub turns a scheduled workflow off after 60 days without activity in a
  public repository.

## Revisit when

- `loopctl` can publish tickets to GitHub itself.
- Someone other than the operator needs to change tickets from GitHub.

## Corrections

- 2026-12-27: the limit to open tickets and to a description and a link is superseded by [ADR 0074](0074-every-loop-ticket-gets-an-issue-that-lists-its-records.md).
- 2026-12-31: the script `scripts/loop_board_sync.py` is now `loop_board_sync.py` in [JasperHG90/loop-board](https://github.com/JasperHG90/loop-board), as [ADR 0084](0084-the-loop-board-sync-has-its-own-public-repository.md) records.
