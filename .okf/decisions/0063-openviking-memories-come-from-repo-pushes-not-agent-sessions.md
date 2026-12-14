---
type: decision
title: "ADR 0063: OpenViking memories come from repo pushes, not agent sessions"
description: "ov-sync-consumer turns each push that changes .okf Markdown into entity-only OpenViking sessions, while agent sessions stay uncaptured."
tags: [adr, decision, openviking, memory, ov-sync]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-14T12:47:34Z
status: draft
sources:
  - resource: ".github/actions/openviking-sync/sync.py"
  - resource: "applications/ov-sync-consumer/internal/consumer/mapping.go"
related:
  - /decisions/0020-agents-use-openviking-through-tools-only.md
---

# ADR 0063: OpenViking memories come from repo pushes, not agent sessions

## Context

[ADR 0020](/decisions/0020-agents-use-openviking-through-tools-only.md)
stopped agents from capturing every session, because the traffic was too
high. Since then nothing writes OpenViking memories on its own. The repo's
`.okf/` bundle still reaches OpenViking as resources through ov-sync, but its
facts never become memories. Spikes against OpenViking 0.5.6 showed one
session that holds the changed files of a push costs one extraction call,
gives entity cards that cite their ADRs, and links each card to the file's
`viking://` URI when the message cites it, so deleting the file later unlinks
the card.

### Who this affects

The operator, who reads memories through Hermes and the CLI, and anyone who
changes the openviking-sync action or ov-sync-consumer.

## Decision

The openviking-sync action writes a push manifest after a run that changed
`.okf/` Markdown, and ov-sync-consumer turns it into OpenViking sessions that
extract entity memories. Agent sessions stay uncaptured, as ADR 0020 says.
A push is a deliberate, reviewed change, so it is worth one extraction call;
an agent turn is not. Rejected: turning capture back on with a smaller
budget, which still extracts every turn; and OpenViking's `ov compile`, which
needs VikingBot, and VikingBot cannot authenticate under OIDC.

- The manifest **MUST** list only `.okf/**/*.md` files other than the
  generated `index.md`, with a diff against the bucket's old copy for a
  changed file, the whole text for an added one, and the path for a deleted
  one.
- A repository **MUST** opt in through the action's `push-manifest` input.
- The consumer **MUST** send sessions with `memory_types: ["entities"]` only
  and peer memory off. An instruction line in a session became a fake
  preference memory in a spike; entity-only sessions cannot write one.
- Every file message **MUST** cite the file's `viking://` URI, so resource
  deletes unlink the memories.
- A session **MUST NOT** hold more than 70 KB of message text, the largest
  size measured to extract within the model's 120 s timeout, unless it
  holds one file's message alone: a file is never split across sessions.
- The push path **MUST NOT** hold up the file sync.

## Consequences

### What becomes easier

- Memories follow the knowledge bundle without any agent capture.
- Each memory links back to the `.okf/` file it came from.

### What becomes harder

- The consumer now owns session state: chunk ids, attempts and the wait for
  each extraction task.
- A big push becomes several sessions and several extraction calls.

### Risks we accept

- Each extraction may reword unrelated entity cards that it merges into.
  The facts stay; the wording drifts.
- Deleting a file unlinks its memories but keeps their facts, so a deleted
  page's facts can outlive it.
- A failed extraction may write part of its memories before the retry runs.

## Revisit when

- OpenViking splits large sessions itself within the model's timeout, or the
  extraction model changes.
- Memory churn from rewording makes recall worse.
- `ov compile` works under OIDC.
