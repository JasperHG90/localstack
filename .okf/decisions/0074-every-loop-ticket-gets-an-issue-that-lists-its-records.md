---
type: decision
title: "ADR 0074: Every loop ticket gets an issue that lists its records"
description: "The sync gives done and dropped tickets an issue too, and each issue lists the ticket's reviews, spikes, judgements and other records."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-27T18:20:49Z
status: stable
sources:
  - resource: "scripts/loop_board_sync.py"
related:
  - /decisions/0073-github-mirrors-the-loop-s-tickets-one-way.md
verified:
  - by: human:JasperHG90
    at: 2026-12-27T18:29:40Z
---

# ADR 0074: Every loop ticket gets an issue that lists its records

## Context

ADR 0073 copies only the open tickets to GitHub, and an issue holds only the
plan's description and a link to it. The loop records much more about a ticket:
its reviews, spikes, judgements, eval and landing commit. Those files are spread
over eight folders, and `loopctl` packs them into an archive after a ticket is
done. The operator wants to open any ticket on GitHub and see that record.

### Who this affects

Whoever runs the loop, and anyone who watches this repository's issues.

## Decision

Every ticket on the ledger gets one issue and one card, done and dropped tickets
included. The issue lists the ticket's records, each with its result and a link.
One page then answers what was decided about a ticket and why.

Rejected:

- **Records only for tickets from now on.** It opens about 150 fewer issues, but
  the operator asked for all tickets.
- **The full text of each record in the issue.** It would copy long files that
  the `loop-state` branch already shows.

The rules:

- An issue **MUST NOT** hold the text of a plan or a review. It holds the plan's
  description, the reason a ticket was dropped, the question of each spike, the
  verdict of each review and the answer of each judgement.
- An issue **MUST NOT** name the account that signed or granted a step, because
  the ledger records that account by email address.
- A run **MUST** cap the issues it opens for closed tickets, so that it ends
  within its job's time limit.
- The sync **MUST NOT** change a card that the operator archived.

## Consequences

### What becomes easier

- A ticket's reviews, spikes and judgements are one click from the board, also
  after `loopctl` has packed the files.

### What becomes harder

- The Kanban view holds every done ticket until the operator archives the cards.
- The sync now reads more of the ledger's file formats, so a change to them in
  `loopctl` can break it.

### Risks we accept

- Opening and closing the old tickets' issues sends notifications to everyone
  who watches the repository.
- Drop reasons and spike questions become public issue text. The `loop-state`
  branch already made them public.

## Revisit when

- `loopctl` can publish a ticket's record itself.
- The board nears the number of items GitHub allows in a project.

## Supersedes

- The limit to open tickets and to a description and a link of [ADR 0073](0073-github-mirrors-the-loop-s-tickets-one-way.md): done and dropped tickets need an issue too, and an issue has to list the ticket's records.

## Corrections

- 2026-12-31: the script `scripts/loop_board_sync.py` is now `loop_board_sync.py` in [JasperHG90/loop-board](https://github.com/JasperHG90/loop-board), as [ADR 0084](0084-the-loop-board-sync-has-its-own-public-repository.md) records.
