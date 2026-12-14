---
type: plan
title: 'Plan: ov-memories-from-pushes'
description: Build OpenViking entity memories from each push that changes .okf files, through a CI push manifest and one consumer session per push.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:39:11+00:00'
slug: ov-memories-from-pushes
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# ov-memories-from-pushes

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

Since [ADR 0020](/.okf/decisions/0020-agents-use-openviking-through-tools-only.md)
turned off session capture, nothing writes memories into OpenViking on its own.
This ticket builds them from repo pushes instead: each push to `main` that
changes `.okf/` files becomes OpenViking sessions of at most 70 KB each,
each chunk committed once, so the
entity memories follow the knowledge bundle as it changes. Agent sessions stay
uncaptured.

1. CI. `.github/actions/openviking-sync/sync.py` already knows which files it
   uploads and deletes (by sha256 against the bucket's manifest under the repo's _state folder). After the
   uploads and deletes, it writes one push manifest at
   the bucket key OWNER/REPO/_state/pushes/SHA.json: repo, sha, the commit subject
   (`git log -1 --format=%s`, which works in a shallow checkout), and the
   added, changed and deleted `.okf/**/*.md` files, generated `index.md`
   files left out. Only Markdown goes in: `.okf/` also holds `.drawio` XML,
   300 to 490 KB `.drawio.png` exports rebuilt on every diagram change, and
   prototype scripts, whose diffs are noise to an entity extractor. For a changed file it holds a unified diff, made with `difflib`
   between the object it GETs from the bucket before overwriting it and the
   new file. That diff is against what OpenViking holds, covers a push of
   several commits, and needs no change to the callers' `actions/checkout`
   depth. The CI policy already allows GET and PUT under the repo's own
   prefix (`deployments/infrastructure/services.tf`). An action input turns
   the manifest on. The other onboarded repos pin the action by commit, so
   they see nothing until they bump the pin and set the input.
2. Consumer. `applications/ov-sync-consumer/internal/consumer/mapping.go`
   skips `_state/` today. A key matching _state/pushes/SHA.json under a mapped
   prefix is routed to a new push path instead. The file worker only records
   the push as queued in the delivery record and acks, so the file sync never
   waits on it. One push goroutine sends queued pushes one at a time, outside
   the file workers' rate limiter, and its OpenViking calls take at most one
   of the `POOL_SIZE` slots. A push does not wait for its files' delivery:
   OpenViking links a memory to any URI written into its text, whether or not
   the resource exists yet, and deleting the resource later still finds it
   (spike:ov-memories-from-pushes/2, spike:ov-memories-from-pushes/4). It sends
   one or more sessions per push. Messages are grouped into sessions of at
   most 70 KB of message text, never splitting a file's message; a single
   message over 70 KB goes alone in its own session. 70 KB (about 37k tokens,
   55 s) is the largest session measured to extract in one call, and
   `deployments/applications/services/openviking/ov.conf.json` gives the
   extraction model a 120 s timeout and one retry. OpenViking 0.5.6 splits
   extraction into batches only when an `auto_commit_policy` threshold is
   set, so the consumer does the splitting itself. Recent pushes changed 60
   to 70 `.okf/` files with 220 to 470 KB of diff, so a big push becomes
   several sessions. Each session is `POST /api/v1/sessions` with a session
   id derived from the sha, the chunk number and the attempt, so a crash
   between create and record cannot open a stray session, with memory_policy
   self enabled, peer disabled,
   `memory_types: ["entities"]` and working memory disabled, then one message
   per file: the diff for a changed file, the whole text for an added one, and
   "file X was deleted" for a delete. Every message cites the file's
   `viking://user/jasper/resources/projects/<repo>/...` URI. The first message
   is neutral framing ("Push <sha> changed these files: <subject>") plus one
   line asking that each memory keep its source file's URI as a link. The
   link forms only when the extraction model writes the URI into the memory
   text (spike:ov-memories-from-pushes/2). The operator's scratch spike saw a
   longer instruction line turn into a fake preference memory; with
   `memory_types: ["entities"]` no preference can be written, so this line
   cannot do that. Then it commits the session and polls the commit's
   background task. A chunk counts as delivered when that task completes; a
   task that fails is sent again as a new attempt with a new session id,
   because a committed session cannot be committed again. The record keeps
   each chunk's session id and attempt before the messages go, so a retry
   never opens a second session for one chunk attempt. The 70 KB chunking is
   shared with the backfill ticket `ov-memories-backfill`. Failures use the
   record's existing pending backoff, and catch-up picks up a manifest with no settled entry, so a lost
   event still produces its session.
3. Knowledge. A draft decision record written with kmctl's `new` tool (kind
   decision) partly reverses ADR 0020: memories now come from repo pushes,
   and agent sessions are still not captured. ADR 0020 gets a dated
   `## Corrections` line pointing to it. `.okf/components/ov-sync-consumer.md`,
   `.okf/architecture/cluster-c4/data.drawio` (the consumer's box and its
   arrow to OpenViking) and `.okf/summary.md` change where the change makes
   them wrong. The one-shot backfill of the current `.okf/` state is ticket
   `ov-memories-backfill`. `docs/`, the rules judge config and the VikingBot compile are
   out of scope.

Measured against live OpenViking 0.5.6 in a scratch spike outside the repo:
one session per push with three files was one extraction call. Whole files
were 70 KB, about 37k tokens and 55 s, and gave four good memories. Diffs were
14 KB, about 12k tokens and 44 s, and gave focused memories. A memory links to a resource URI only when the message cites it, and
deleting the resource unlinks the self memories and keeps their facts.

The outcome that shows it worked: after one push to `main` that changes an
`.okf/` file, OpenViking holds one committed session per chunk of that
push's manifest (one for a small push), entity memories linked to the changed
file's URI appear, a redelivered manifest event opens no second session for
any chunk, and the file sync's log lines for that push arrive
no later than before.

## Problems

- P1: Since ADR 0020 nothing turns repo knowledge into OpenViking memories, so a change to `.okf/` never reaches the memory tree
- P2: The bucket holds only file contents, so the consumer, which sees objects and not git, cannot tell which files one push changed or build a diff of them
- P3: ADR 0020, the ov-sync-consumer component page and the data container diagram say the consumer only mirrors files and nothing writes memories automatically

## Goals

- G1: Each push to `main` that changes `.okf/` files becomes entity memories exactly once, linked to the files' URIs, without slowing the file sync
- G2: The knowledge bundle says where memories come from and why

## Outcomes

### O1: The openviking-sync action writes a push manifest with diffs when its input asks for one
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `.github/actions/openviking-sync/sync.py`, `.github/actions/openviking-sync/action.yml`, `.github/actions/openviking-sync/README.md`, `.github/workflows/openviking-sync.yaml`, `cli/tests/test_openviking_sync_action.py`
- checked by: tests in `cli/tests/test_openviking_sync_action.py` for a push with an added, a changed (diff against the old object) and a deleted `.okf/` Markdown file, `index.md` and non-Markdown files left out, and no manifest when the input is off or no `.okf/` file changed
- seen by: calling code

### O2: The consumer turns each push manifest into one committed OpenViking session per chunk of at most 70 KB, off the file sync's path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/record.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `new:applications/ov-sync-consumer/internal/consumer/push.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/main.go`, `deployments/applications/services.tf`, `deployments/infrastructure/services.tf`
- checked by: Go tests against the fake OpenViking: one session per chunk of at most 70 KB with the memory_policy above and one message per file citing its URI and the one link-keeping line, no second session for a chunk on redelivery or after a crash between create and commit, a failed extraction task retried as a new attempt, catch-up sends an unrecorded manifest, and file events keep flowing while a push is slow; then one live push checked in OpenViking and the consumer's logs
- seen by: operator

### O3: A draft decision record, the component page, the data diagram and the summary say memories come from pushes
- kind: support
- goal: G2
- fixes: P3
- needs: O2
- touches: `.okf/decisions/0020-agents-use-openviking-through-tools-only.md`, `.okf/components/ov-sync-consumer.md`, `.okf/architecture/cluster-c4/data.drawio`, `.okf/summary.md`
- checked by: `kmctl check` and `just pre_commit` (which exports the changed diagram)
- seen by: operator

## Could invalidate this plan

- R1: The consumer's OpenViking identity (identity-token role `openviking-ov-sync-consumer`, account `lab`, user `jasper`) may be refused `POST /api/v1/sessions` or its commit, or its committed memories may land outside `jasper`'s memory tree (for example in an agent space). Either way the consumer cannot be the one that sends sessions, and the push path would move to another identity or job. Settled by spike:ov-memories-from-pushes/1: a token from that role created, messaged and committed an entities-only session, and its one memory landed under `viking://user/jasper/memories/entities/`, with nothing written elsewhere.
- R2: If OpenViking 0.5.6 links a memory to a cited URI only when the resource already exists at extraction time, the wait for the cited keys' delivery is needed. If it links whatever exists, the wait is dead weight. If it never links a URI that appears later, a push sent before its files land loses its links for good, and the ordering design changes. Settled by spike:ov-memories-from-pushes/2 and spike:ov-memories-from-pushes/4: a memory citing a URI that did not exist at commit got the link in its text and `resource_refs`, and a later recursive delete of that resource unlinked it just as for one that existed first. The wait for delivery is dropped from O2.
