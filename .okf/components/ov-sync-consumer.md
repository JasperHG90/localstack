---
type: component
title: ov-sync-consumer, repo docs into OpenViking
description: "How repo docs in the ov-sync bucket reach OpenViking: one Go binary run as a receiver sidecar inside the seaweedfs job and as a consumer on radxa, joined by the JetStream stream OV_SYNC. The consumer writes text, uploads every other file into a folder it owns, sends each version once by a NATS key-value record, repairs lost events with a catch-up pass, turns CI push manifests into entity-memory sessions, and backfills a repo's `.okf/` into memories once."
tags: [ov-sync-consumer, openviking, seaweedfs, nats, jetstream, go, component]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-11-15
sources:
  - id: main
    resource: applications/ov-sync-consumer/main.go
  - id: receiver
    resource: applications/ov-sync-consumer/internal/receiver/receiver.go
  - id: consumer
    resource: applications/ov-sync-consumer/internal/consumer/consumer.go
  - id: catchup
    resource: applications/ov-sync-consumer/internal/consumer/catchup.go
  - id: record
    resource: applications/ov-sync-consumer/internal/consumer/record.go
  - id: push
    resource: applications/ov-sync-consumer/internal/consumer/push.go
  - id: backfill
    resource: applications/ov-sync-consumer/internal/consumer/backfill.go
  - id: openviking-client
    resource: applications/ov-sync-consumer/internal/consumer/openviking.go
  - id: mapping
    resource: applications/ov-sync-consumer/internal/consumer/mapping.go
  - id: stream
    resource: applications/ov-sync-consumer/internal/stream/stream.go
  - id: golden-generator
    resource: applications/ov-sync-consumer/internal/consumer/testdata/gen_sanitize_golden.py
  - id: justfile
    resource: applications/ov-sync-consumer/justfile
  - id: seaweedfs-jobspec
    resource: deployments/infrastructure/services/seaweedfs.hcl
  - id: consumer-jobspec
    resource: deployments/applications/services/ov-sync-consumer.hcl
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: infra-variables
    resource: deployments/infrastructure/variables.tf
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: jobspec-test
    resource: cli/tests/test_seaweedfs_jobspec.py
---

# ov-sync-consumer, repo docs into OpenViking

CI uploads each repo's `docs/` and `.okf/` to the SeaweedFS bucket `ov-sync`,
laid out as `<owner>/<repo>/...`, plus `<owner>/<repo>/_state/manifest.json`
for CI's own use. ov-sync-consumer makes
`viking://user/jasper/resources/projects/<repo>/` match that bucket. Why it is
split into a receiver, a queue and a consumer is
[ADR 0026](/decisions/0026-repo-docs-reach-openviking-through-a-webhook-receiver-a-jetstream-queue-and-a-consumer.md).
It was built by the loop ticket `ov-sync-consumer`. The CI upload is the
ticket `ci-openviking-sync`.

A second prefix, `JasperHG90/local/`, maps to
`viking://user/jasper/resources/local/`. The operator writes it with ovsq
from folders no CI can reach, using a 15-minute `local-ov-sync` STS session
from `localstack token s3 local-ov-sync` (ticket `ovsq-keyless-local-sync`).
It maps to its own folder, never `resources/` itself, because catch-up
deletes every file under a mapped folder that has no bucket object.

## The pieces

| Piece | Where |
|---|---|
| Source and tests (Go module) | `applications/ov-sync-consumer/` |
| Image build, `test-one` | its `Dockerfile` and `justfile`; the tag is `ov_sync_consumer_image` in both roots' `services.tf` |
| Go gates | the `ov-sync-consumer-go` hook in `.pre-commit-config.yaml` (prek fetches Go 1.27.4) |
| Receiver | task `receiver` in `deployments/infrastructure/services/seaweedfs.hcl` |
| Consumer | `deployments/applications/services/ov-sync-consumer.hcl`, `nomad_job.ov_sync_consumer` |
| Webhook bearer token | `default/seaweedfs/webhook` in `deployments/infrastructure/secrets.tf` |
| OpenViking identity (`lab`/`jasper`) | the `ov-sync-consumer` entry in `var.vault_openviking_workloads` |
| Bucket and its keyless role | `ov-sync` in `local.buckets` (applications `storage.tf`) and in `local.seaweedfs_keyless_jobs` (infrastructure `services.tf`) |
| Prefix map | `prefixes` in `nomad_job.ov_sync_consumer`, rendered to `local/prefixes.json` |

## Receiver

A prestart sidecar in the seaweedfs group, listening on `127.0.0.1:20500`.
SeaweedFS's `notification.toml` sends filer events under
`/buckets/ov-sync/` there with the bearer token. The receiver checks the
token, then publishes the raw event to `ovsync.events` with a `Msg-Id` that
is the SHA-256 of the event's canonical JSON, so a redelivered webhook is
dropped inside the stream's two-minute dedupe window. It holds no OpenViking
or S3 credential.

It owns the group's network namespace and both static ports, and the
seaweedfs task joins with `network_mode = "task:receiver"`. Its exit fails
the whole alloc, so it is written never to exit on an outside fault:

- It starts with NATS unreachable and reconnects forever.
- While it cannot publish it answers 503 at once (no publish buffering), and
  the webhook retries.
- It never creates the stream. Until the consumer has created it, every
  event gets 503.
- It reads the token file on every request, so the template is
  `change_mode = "noop"` and a rotated token still takes effect.
- 96 MB memory limit with `GOMEMLIMIT=40MiB`.

## Consumer

On radxa, host network, no port. Each of `POOL_SIZE` (4) workers fetches one
message at a time. The OpenViking client takes one of `POOL_SIZE` slots for
each request, workers and catch-up alike, so at most four OpenViking requests
are in flight. A slot is held for one request, never while waiting on the
folder-delete lock, so the two cannot deadlock. Two events for one file are
handled one after the other: a worker takes a lock on the file's OpenViking
URI before it reads the object and keeps it until OpenViking has the result,
so an older read never lands after a newer one. It takes that lock before the
folder-delete lock and never while holding it. A shared limiter starts at
most `RATE_PER_SECOND` (2) events a second, which bounds the VLM calls each
write triggers.

For each event it strips `/buckets/ov-sync/` from the key, skips folder
events, and maps the key through the prefix map. Keys under `_state/`,
unmapped prefixes and junk are skipped, except push manifests (below). Junk is OS files (`.DS_Store`,
AppleDouble `._*`, `Thumbs.db`, `desktop.ini`), anything under
`__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`,
`node_modules/`, `.venv/`, `.git/`, `.claude/` or `.terraform/`, and
`*.pyc`, `*.pyo`, `*.jsonl`, `*.log` (operator, 2026-12-01: never send the
last four).

The key's OpenViking URI is the name OpenViking stores, not the raw one.
OpenViking 0.5.6 passes a write's `uri` and an add's `to` through
`normalize_storage_target_uri`, which rewrites each path segment holding
whitespace: characters other than Python word characters, `-`, `.`, U+0080 to
U+02AF and the Cyrillic, Arabic and CJK ranges become `_`, runs of `_` merge, `_` and `.` go from both ends, the segment is cut to
50 code points with no hash, and a Win32 device stem gets a leading `_`.
fs/ls, fs/stat and DELETE take a URI as sent, so a raw name finds nothing
and deletes nothing (spike:ov-sync-consumer-real-names/1). `StorageURI` in
`mapping.go` ports that rule, and every write, upload `to`, listing, delete
and key lock uses its result. 23 of the 1361 real keys change. A golden
table, `testdata/sanitize_golden.json`, holds what OpenViking's own function
gives for every real key and for names where Python and Go differ (code
point length, U+001C to U+001F and other whitespace, letters and numbers
outside ASCII, device names, cuts that drop an extension).
`testdata/gen_sanitize_golden.py` makes it inside the OpenViking image
(`just golden` in the module), and `TestStorageNameMatchesOpenViking` checks
the port against every row. The repository is public, so the real key names
are not in it: `testdata/real_keys.txt` is the list `anonymize_keys.py`
writes from a copy kept outside it (`just anonymize PATH`). Each run of
letters or digits becomes a pseudo-word of the same length and classes, and
punctuation, spaces, extensions and junk-filter names stay, so OpenViking
renames the same 23 keys the same way; the script checks that against
OpenViking's function before it writes.

Two keys that map to one URI, such as `Team _ Metrics.pdf` and
`Team Metrics.pdf`, would replace each other, and OpenViking says nothing
(the spike). So of the keys in the bucket that map to one URI only the owner
is sent: the first by name whose record entry holds the URI (any outcome
but `collision`), or the first by name when none does. Both paths list the bucket
prefix and pick the same owner. Each other key is recorded as a `collision`
and logged at WARN once per version as `key collides with another`. A key
already in OpenViking is never replaced by one that arrived later. When a
colliding key leaves the bucket nothing is deleted. When the owner leaves,
its file stays, and the next catch-up pass sends the next key over it once.
No real keys collide today. Why owner and not lexical order alone is
[decision 0041](/decisions/0041-the-key-already-holding-a-renamed-path-keeps-it.md).

Then it reads the object's current state with one GET, because the webhook
delivers out of order. The GET's ETag names the version, and the version is
sent only when the delivery record has not settled it:

- An empty or whitespace-only object is skipped with an INFO
  `blank file skipped` line and no OpenViking call, since OpenViking refuses
  it with 400 (spike:ov-sync-consumer-catchup-loop/1). An object emptied in
  the bucket therefore keeps its last copy in OpenViking.
- Text that `content/write` creates (`.md .txt .json .yaml .yml .toml .py
  .js .ts`, any case) goes through `POST /api/v1/content/write` with
  `wait: true`, one file per call. Never `content/batch-write`, which 404s
  under missing folders (spike:ov-sync-consumer/7). A text object that is
  not valid UTF-8 is skipped with an INFO `binary file skipped` line, because
  the JSON write would turn its bytes into U+FFFD.
- Every other object is uploaded into `D/name`, the folder it owns
  ([ADR 0039](/decisions/0039-ov-sync-uploads-every-non-text-file-into-a-folder-it-owns-and-sends-each-version-once.md)):
  `POST /api/v1/resources/temp_upload` (multipart field `file`) streams the
  object from SeaweedFS with its exact Content-Length, never held in memory,
  then `POST /api/v1/resources` with `to: D/name`, `source_name: name`,
  `wait: true`. `to` is the stored name, but the temp_upload file name and
  `source_name` are the key's raw base name, so a 50-character cut never
  strips the extension OpenViking's parser chooses by. OpenViking replaces what `D/name` held with what it makes of
  the file: the image itself, or a preview, a grid and `tiles/` for one over
  4096 px, converted Markdown for pdf, html, csv, sh, docx and files without
  an extension, `NAME.md` for drawio, an unpacked tree for a zip
  (spike:ov-sync-consumer-catchup-loop/1, /4). Before the add, a plain file
  at `D/name` (the damaged copy an old text write left) is deleted, but only
  when `ls D` lists it with `isDir` false.
- The add's `result.root_uri` and the write's `result.uri` say where
  OpenViking stored the file. The consumer records that as the entry's
  `location`. When it differs from the predicted URI it logs a WARN
  `stored the file somewhere other than predicted` naming both, and the
  response wins.
- Every change that reaches OpenViking logs one INFO line with its `uri`:
  `OpenViking file written`, `OpenViking file uploaded`,
  `OpenViking path deleted`, or, for an add that errored or timed out but
  left the file stored, `add failed but OpenViking stored the file`. A delete
  of a path OpenViking did not hold logs nothing. Counting these lines counts
  what the consumer sent.
- A temp_upload or add gets a 10-minute client timeout, other requests 150 s.
  OpenViking ignores the add's own `timeout` field and finishes an add after
  the client hangs up (spike:ov-sync-consumer-catchup-loop/3, /4). So when an
  add errors or times out, the consumer walks `D/name`: a file there with a
  `modTime` at or after the add started (to the second) means OpenViking
  stored this version, the 500-with-files case and the slow add, and it
  counts as delivered. An older file is the last version's, so a failed
  update is retried. Because `modTime` is to the second, an add waits for the
  second after the folder's newest file before it starts.
- The object is gone: a text key's file at its recorded location is deleted
  with `DELETE /api/v1/fs`, then each folder above it up to the mapped root
  that holds no file at any depth is removed with `recursive=true`. An
  upload key's folder `D/name` is deleted with `recursive=true` once.
  OpenViking 0.5.6 leaves every recursively deleted folder listed for good
  with nothing in it, text folders too (a ghost; a tiled image's ghost keeps
  an empty `tiles/`). So a folder that lists nothing but empty folders
  counts as gone and is never deleted again, and a delete is checked by
  listing the folder again, never by `fs/stat`, which answers 200 for a
  removed folder. A key recorded as a collision deletes nothing, and while
  another key in the bucket maps to the same URI the file stays for it.
  Either way the key's record entry goes too. A recursive delete holds a
  lock that keeps every write out until it is done.

### Push sessions

With its `push-manifest` input on, the openviking-sync action writes
`<owner>/<repo>/_state/pushes/<sha>.json` after a run that changed `.okf/`
Markdown other than `index.md`: the commit subject and, per file, a diff
against the bucket's old copy, the whole text, or a delete
([ADR 0063](/decisions/0063-openviking-memories-come-from-repo-pushes-not-agent-sessions.md)).
A worker that gets its event only records it as `queued` and acks, so the
file sync never waits. One push goroutine, outside the rate limiter, sends
queued manifests one at a time, so it holds at most one OpenViking slot.

It splits the messages into chunks of at most 70 KB, each a session
`push-<sha>-<chunk>-<attempt>` with memory policy self only, peer off,
`memory_types: ["entities"]` and working memory off. The first message names
the push and asks that each memory keep its file's `viking://` URI; each
other message is one file, citing that URI. It commits the session and polls
the commit task: a chunk is delivered when the task completes, and a failed
task goes again as a new attempt. The entry's `push` field holds each chunk's
session, attempt and task before the session is created, so a restart resumes
the same session and sends only the messages it is missing. Failures count
toward the same backoff and 5-failure limit as files. Catch-up queues any
listed manifest whose version is not settled.

Session ids carry no manifest version, so they stay unique only while the
push's record entry lives. Nothing deletes manifests, and `CarryOver` does
not copy push entries; a move to a new record bucket would reuse old ids.

### Backfill

Push sessions cover `.okf/` changes from their deploy on. Knowledge written
before then, most of which never changes again, reaches the memories through
a one-shot `ov-sync-consumer backfill <owner>/<repo>/ <backup-dir>`, run in
the consumer's allocation so it has the consumer's environment and identity.
The image has no shell, so the binary is called by path:

```
alloc=$(nomad job allocs -t '{{range .}}{{if eq .ClientStatus "running"}}{{.ID}}{{end}}{{end}}' ov-sync-consumer)
nomad alloc exec -task consumer "$alloc" /ov-sync-consumer backfill JasperHG90/localstack/ /alloc/data/memories-backup-1
```

1. It reads every `.okf/` Markdown object under the prefix, leaving out
   `index.md` as CI's push manifest does, and groups the files: one group
   per top-level `.okf/` folder and one for the files directly in `.okf/`
   (`summary.md`, `manifesto.md`, `log.md`). Each group splits into 70 KB
   sessions with the push path's chunking, framing line, policy and
   whole-file message.
2. It copies the user's memory tree, `viking://user/<name>/memories/` for the
   user whose resources the prefix maps to, file by file with `fs/ls` and
   `content/read?raw=true`, summaries included, into
   `<backup-dir>/user/<name>/memories/`. The folder must not exist yet, so a
   rerun never overwrites the copy taken before the first send. When any
   part of the copy fails, or OpenViking does not list the memory folder, it
   sends nothing.
3. It sends the sessions one at a time through the push path's sender. A
   chunk counts as sent when its commit task completes, and a failed task
   goes again as a new session, at most five times per run. The run stops at
   the first chunk it cannot send.

Each chunk's record entry is saved, with its session id, before the session
gets a message, so a run cut short resumes the same session and a rerun
skips every chunk already sent. The key is
`\x00backfill/<owner>/<repo>/<group>/<id>`, where `id` is the first 16 hex
digits of the SHA-256 of the chunk's messages and the session is
`backfill-<id>-<attempt>`. The leading NUL byte keeps it under no prefix, so
catch-up's prune never drops it, as with the `CarryOver` mark. Keying on the
text means a rerun over unchanged files finds every chunk. If a chunk's
entry were lost, the same session id would still find the commit task, for
as long as OpenViking keeps it (about a day for a completed one).
A file changed since the last run changes its chunk's key, so that chunk
goes again with the current text.

The backfill deletes nothing. The backup is the way back if merging into
the existing entity memories goes wrong, and restoring it is manual. List
it with `nomad alloc fs "$alloc" alloc/data/memories-backup-1/user/jasper/memories`
and fetch a file with `nomad alloc fs "$alloc" alloc/data/<path>`, or copy
the folder from `/opt/nomad/data/alloc/<alloc>/alloc/data/` on radxa. The
allocation folder goes when the allocation is replaced, so fetch the backup
before the next deploy. The run shares the task's 128 MB memory limit with
the consumer, and the full `.okf/` (about 1 MB, 15 sessions) takes as long
as 15 extractions.

### Delivery record

The NATS key-value bucket `OV_SYNC_DELIVERED_V2`, which the consumer creates
at start the way it creates the stream, holds one entry per bucket key: the
ETag last handled, its outcome, and for a delivery its `location`.

- `delivered`, or `skipped` (blank, or text that is not UTF-8).
- `queued`: a push manifest waiting for the push goroutine.
- `collision`: another key owns the URI. Judged again on every send, so the
  key goes once the owner leaves.
- `refused`: a 4xx other than 401, 403, 404, 408, 409 and 429. Final at once.
- `pending`: any other failed send, such as a held folder lock, a connection
  error or timeout with nothing stored, or a 5xx that stored nothing. The
  entry also holds how many sends failed and when the next may happen: 15
  minutes, 1 hour, 6 hours and 24 hours after the 1st to 4th failure
  (operator, 2026-12-01).
- `failed`: the 5th failure. Final until the ETag changes.

The event path and catch-up both record the outcome of their own sends, and
both skip a key whose current ETag is settled: any outcome but `pending`, or
`pending` and not yet due. Whichever path reaches a due key first sends it,
so no version is sent more than five times and an outage shorter than the
31 hours those waits add up to loses nothing. A new ETag starts afresh.
Every send reads the record under the key lock, so whichever of catch-up and
the event path takes the lock second skips the version. Keys are base64url-encoded, since NATS allows few
characters in its keys.

v0.2.1 moved the record from `OV_SYNC_DELIVERED` to `OV_SYNC_DELIVERED_V2`.
The old consumer addressed renamed files by their raw names, so its record
said delivered for renamed folders its own catch-up had deleted, and pending
for renamed uploads that had landed after a 500. The new record starts from
what OpenViking holds at the predicted names: a present copy newer than its
object is recorded delivered without a send, an absent one is sent once. At
the first start `CarryOver` takes one thing from the old bucket: each
`pending` entry whose ETag matches the current object, with its failure count
and retry time, marked `carried`, because the event for that version was
already acked and nothing else would retry it. A carried entry is sent when
due, unless OpenViking's copy at the predicted name is newer than the object:
that is a renamed upload that landed, so it is recorded delivered. An entry
under a key starting with a NUL byte marks the copy done. The old bucket is
left in place for a rollback, to be deleted in a follow-up once a redeploy
shows two quiet catch-up passes.

While an event is handled, including while it waits on the key lock, the
worker sends JetStream an in-progress ack three times per `AckWait` (5
minutes), so a slow add is not handed to a second worker.

An event is acked once OpenViking accepts, or once a failed send is recorded
as pending: from then on the record, not JetStream, decides the retry. Any
other failure, such as a bucket read, a delete or a record that does not
answer, is retried with a delay doubling from 2 s to 30 s. After 20 tries
(about eight minutes) the event is copied to `ovsync.dead` with an
`Ov-Sync-Error` header and terminated. If a failed send is behind it, the
version is recorded as pending, not given up. A body that is not JSON goes
there at once.

OpenViking answers a write or delete with 409 `lock acquire timed out` when it
gives up waiting for a folder lock, and that lock can stay held for minutes,
probably by its own folder summary. A send that meets it is recorded as
pending and logged at INFO as `folder busy, retry deferred`. A delete that
meets it is retried by JetStream and logged at INFO as `folder busy`, and
catch-up skips that file until its next pass. The first 189-file sync hit
the lock dozens of times and took over 20 minutes; what holds the lock is
the stub `ov-sync-consumer-lock-scope`.

The catch-up pass runs at start and every 15 minutes. For each mapped
prefix it walks the OpenViking folder first, then lists the bucket, so the
object behind every file the walk saw is in the listing. It lists OpenViking
one folder at a time and follows `has_more`, because a recursive `fs/ls`
stops three levels down and at 1000 entries. It compares which keys are
present, not content:

- A key is looked for at its location: the record's `location`, or else the
  predicted URI. A text key is present when its file exists, an upload key
  when its folder holds a file at any depth. Catch-up never looks inside a
  present upload folder, so tiles, previews and converted files are never
  touched. Of colliding keys only the owner is looked for, and the rest are
  recorded as collisions.
- A missing key is sent through the same path as an event, unless the record
  has settled its version. A present key whose version is pending and due,
  such as a failed update over the old version's files, is sent the same
  way.
- A present key with no record entry is recorded as delivered without being
  sent, after a check under the key lock that the object is unchanged and
  OpenViking's copy is from a later second than it. That is how the first
  pass after the record arrived fills it. An older copy is left for its event.
- Every predicted URI and recorded location of a listed key is claimed, and
  nothing claimed is deleted. A folder that is not a claimed upload folder,
  holds no claimed URI below it and holds a file is deleted once with
  `recursive=true`, after a check under the tree lock, by listing the bucket
  prefix, that no key mapping under it arrived since the listing. A folder's
  name decides nothing, so `.okf/`, `docs/` and `v1.2/` are folders like any
  other, and a ghost holds no file so it is deleted only once. Any other file
  no key claims is deleted on its own, after the same check under its key
  lock. A renamed name cannot be turned back into a key, so both checks list
  the bucket. Summaries are never touched. Junk copies already in OpenViking
  go this way, once.
- Record entries for keys the bucket no longer holds are dropped, so a key
  deleted while its event was lost and put back with the same bytes is sent
  again.

The OpenViking token is a Vault identity token minted from
`identity/oidc/token/openviking-ov-sync-consumer`, as hermes mints its own,
with `change_mode = "noop"` and read on every request. The S3 credential
comes from minio-go's web identity exchange under role
`arn:aws:iam::role/ov-sync-consumer`.

## Apply order

Infrastructure first: it creates the webhook token, the keyless role, the
OpenViking identity role and the receiver. Then applications: the bucket and
the consumer. Push the image before either, with
`just -f applications/ov-sync-consumer/justfile release`.

## Invariants and what enforces them

| Must stay true | Enforced by |
|---|---|
| Receiver stays up without NATS and answers non-2xx on a failed publish | `TestReceiverStartsWithoutNATS`, `TestReceiverPublishFailureReturnsNon2xx` |
| Bad token publishes nothing | `TestReceiverRejectsBadToken` |
| Redelivered event dedupes | `TestReceiverPublishesWithMsgID` |
| Current state wins, no batch-write | `TestConsumerAppliesCurrentState` |
| Prefix map, `_state/` skipped | `TestConsumerMapsPrefixes` |
| Ack after success, bounded retries, dead letter | `TestConsumerRetriesThenDeadLetters` |
| A folder lock 409 is `folder busy`, not a failure | `TestLockConflictLogsBusy`, `TestOtherConflictFails`, `TestCatchUpLockConflictIsBusy` |
| A failed send is pending and backs off 15 min, 1 h, 6 h, 24 h, on either path, and the 5th failure is final | `TestPendingVersionBacksOff`, `TestCatchUpRecordsOwnFailure`, `TestDeadLetterLeavesPending`, `TestFifthFailureIsFinal` |
| In-flight requests bounded by the pool | `TestConsumerPoolBound` |
| Recursive delete only on an emptied folder, judged by ls | `TestConsumerFolderDeleteGuard` |
| Catch-up repairs both directions | `TestCatchUpRepairs` |
| Catch-up sees past the recursive ls caps | `TestCatchUpListsWholeTree` |
| Every non-text object is uploaded into `D/name`, text is written | `TestRoutesByType`, `TestImageUploaded`, `TestImageReplacesOldCopies`, `TestUTF8ObjectWrittenExactly` |
| Blank objects, junk (`.claude/`, `.terraform/`, `*.jsonl` and `*.log` included), and text that is not UTF-8 reach nothing, and junk copies go once | `TestBlankObjectSkipped`, `TestOSJunkFiltered`, `TestNonUTF8TextSkipped` |
| The Go port of OpenViking's naming rule matches OpenViking's own function on every golden row | `TestStorageNameMatchesOpenViking` |
| All 1361 real key names are delivered once on the first pass, and two more passes change nothing | `TestReplayRealKeys` |
| A renamed upload or text file is never deleted, a 500 that stored files under the renamed folder counts, the response's location is recorded, the upload keeps the raw file name | `TestRenamedUploadKept`, `TestRenamedServerErrorAccepted`, `TestResponseLocationRecorded`, `TestUploadKeepsRawName` |
| Colliding keys are never both sent, and the key holding the URI keeps it | `TestCollidingKeysRefused` |
| A ghost text folder fails nothing and is not deleted again | `TestTextFolderGhost` |
| The move to `OV_SYNC_DELIVERED_V2` carries only matching pending entries, keeps landed renamed uploads, restores deleted content once, and settles in one pass | `TestMigrationFromProductionState` |
| An upload streams, with its exact Content-Length | `TestUploadStreams` |
| A recorded version is not sent again, and the first pass seeds the record | `TestRecordedVersionNotResent`, `TestFirstPassSeedsRecord`, `TestCatchUpPrunesRecord`, `TestKVRecord` |
| A catch-up pass over an unchanged bucket sends nothing and never touches an accepted folder | `TestCatchUpSteadyState`, `TestCatchUpImages` |
| A ghost is deleted once, and folders are judged by contents | `TestCatchUpGhostDeletedOnce`, `TestCatchUpFoldersJudgedByContents` |
| One add per version across a timeout, a 500 with files and a race, and a failed update retries | `TestTimedOutAddNotResent`, `TestServerErrorWithFilesAccepted`, `TestCatchUpRacesEvent`, `TestFailedUpdateRetried`, `TestFailedUpdateSameSecond` |
| In-progress acks keep a slow event on one worker | `TestSlowAddSendsInProgress` |
| A deleted upload key's folder goes in one recursive delete | `TestEventDeletesUploadFolder` |
| A push manifest becomes chunks of at most 70 KB with the entities-only policy, one message per file citing its URI, and a commit | `TestPushSessionShape` |
| No second session for a chunk on redelivery or restart, and a failed task goes again as a new attempt | `TestPushSessionOnce` |
| Catch-up sends a lost manifest, and a failed push backs off | `TestPushCatchUpAndRetry` |
| File events keep flowing while a push is slow, and pushes hold one OpenViking slot | `TestPushDoesNotBlockFiles` |
| The backfill sends one session per `.okf/` group with whole files, their URIs and the push policy, and leaves out `index.md` and other files | `TestBackfillSessionPerFolder` |
| A large group splits into sessions of at most 70 KB without splitting a file, sent one after another | `TestBackfillSplitsLargeFolder` |
| The memory tree is copied before the first session, and a failed copy sends nothing | `TestBackfillBacksUpFirst` |
| A backfill rerun after catch-up sends no chunk twice, a cut run reuses its session, and the backfill deletes nothing | `TestBackfillRerunAndReadOnly` |
| A failed backfill task goes again as the next session, five tries per run, and a rerun goes on from the attempt reached | `TestBackfillFailedTaskRetries` |
| Both roots deploy the same image | the justfile's tag check |
| The receiver owns the namespace and the service, restart attempts at least three, its template is noop | `cli/tests/test_seaweedfs_jobspec.py` |

The tests use an in-process NATS server and httptest fakes of S3 and
OpenViking, so they need no network.

## Related

- [SeaweedFS](/components/seaweedfs.md)
- [NATS](/components/nats.md)
- [The OpenViking service](/components/openviking-service.md)
- [Node placement](/nodes/placement.md)
