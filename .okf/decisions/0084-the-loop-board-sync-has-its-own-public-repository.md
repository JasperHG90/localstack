---
type: decision
title: "ADR 0084: The loop board sync has its own public repository"
description: "The sync script, its tests and a reusable workflow are in JasperHG90/loop-board, and this repository calls that workflow at a pinned commit."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T11:39:57Z
status: stable
sources:
  - resource: ".github/workflows/loop-board-sync.yaml"
related:
  - /decisions/0073-github-mirrors-the-loop-s-tickets-one-way.md
  - /decisions/0074-every-loop-ticket-gets-an-issue-that-lists-its-records.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T13:07:34Z
---

# ADR 0084: The loop board sync has its own public repository

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

The loop board sync was a script, a workflow and tests in this repository. Other
repositories that run the loop want the same board. Each would need a copy, and
a fix would have to be made in every copy.

### Who this affects

Whoever runs the loop in one of the operator's repositories.

## Decision

The sync is in the public repository
[JasperHG90/loop-board](https://github.com/JasperHG90/loop-board), as a reusable
workflow with its script and tests. A repository gets a board from one short
workflow file and a token.

- This repository **MUST NOT** keep a copy of the script. A fix goes to
  `loop-board`.
- The caller here **MUST** name a full commit SHA of `loop-board`. The called
  code holds `LOOP_BOARD_TOKEN`, so new code reaches it only through a change
  that is reviewed here.

ADR 0073 and ADR 0074 still say what the sync may do.

Rejected:

- **The `toiminnot` repository.** It holds general CI actions under one version.
  The sync follows the file formats of `loopctl` and has to be released with
  them.
- **The loop harness repository.** It is private, so a public repository cannot
  call a workflow in it.
- **A composite action.** Each caller would have to repeat the permissions, the
  time limit and the rule against two runs at once.

## Consequences

### What becomes easier

- A second repository gets the board without new code.
- The tests of the sync run in its own CI.

### What becomes harder

- A fix takes two steps: a commit in `loop-board`, then a new SHA here.

### Risks we accept

- The sync fails here while GitHub cannot serve `loop-board`. The next run
  catches up.
- A private repository needs a token that also has the `repo` scope. This one is
  public and keeps the `project` scope only.

## Revisit when

- `loopctl` can publish tickets to GitHub itself.
