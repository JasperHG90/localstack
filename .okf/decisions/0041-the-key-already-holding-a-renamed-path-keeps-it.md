---
type: decision
title: "ADR 0041: The key already holding a renamed path keeps it"
description: "When two bucket keys land on one renamed OpenViking path, the key already holding it keeps it and the rest are logged as collisions."
tags: [decision]
generated:
  by: process:kmctl/0.18.0
  at: 2026-12-01T22:03:06Z
status: stable
sources:
  - resource: "applications/ov-sync-consumer/internal/consumer/consumer.go"
  - resource: "applications/ov-sync-consumer/internal/consumer/catchup.go"
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:19Z
---

# ADR 0041: The key already holding a renamed path keeps it

## Context

OpenViking 0.5.6 renames path segments with whitespace and cuts them to 50
characters, so two bucket keys can land on one path, and OpenViking lets the
second replace the first (spike:ov-sync-consumer-real-names/1). The event path
and catch-up must pick the same key, or each undoes the other's send. No real
key collides today.

## Decision

We chose to let the key whose delivery record already holds the path keep it
(else the first by byte order) over always picking the first by byte order,
because a key that sorts first but arrives later would otherwise be sent over
one already delivered.

Also rejected: deleting the path when the owner leaves, because it costs a
delete and an empty window for the same end state.

## Consequences

- A delivered key is never replaced, whatever order events arrive in.
- Other keys on the path are recorded as `collision` and logged with the WARN
  line `key collides with another`; when the owner leaves, the next one is
  sent once.
- Each send lists the bucket prefix once to look for colliding keys.
