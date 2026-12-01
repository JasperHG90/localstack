---
type: component
title: ov-sync-consumer, repo docs into OpenViking
description: "How repo docs in the ov-sync bucket reach OpenViking: one Go binary run as a receiver sidecar inside the seaweedfs job and as a consumer on radxa, joined by the JetStream stream OV_SYNC. The consumer writes text, uploads every other file into a folder it owns, sends each version once by a NATS key-value record, and repairs lost events with a catch-up pass."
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
  - id: openviking-client
    resource: applications/ov-sync-consumer/internal/consumer/openviking.go
  - id: mapping
    resource: applications/ov-sync-consumer/internal/consumer/mapping.go
  - id: stream
    resource: applications/ov-sync-consumer/internal/stream/stream.go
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
unmapped prefixes and junk are skipped. Junk is OS files (`.DS_Store`,
AppleDouble `._*`, `Thumbs.db`, `desktop.ini`), anything under
`__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`,
`node_modules/`, `.venv/` or `.git/`, and `*.pyc`, `*.pyo`. Then it reads the
object's current state with one GET, because the webhook delivers out of
order. The GET's ETag names the version, and the version is sent only when
the delivery record has not settled it:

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
  `wait: true`. OpenViking replaces what `D/name` held with what it makes of
  the file: the image itself, or a preview, a grid and `tiles/` for one over
  4096 px, converted Markdown for pdf, html, csv, sh, docx and files without
  an extension, `NAME.md` for drawio, an unpacked tree for a zip
  (spike:ov-sync-consumer-catchup-loop/1, /4). Before the add, a plain file
  at `D/name` (the damaged copy an old text write left) is deleted, but only
  when `ls D` lists it with `isDir` false.
- A temp_upload or add gets a 10-minute client timeout, other requests 150 s.
  OpenViking ignores the add's own `timeout` field and finishes an add after
  the client hangs up (spike:ov-sync-consumer-catchup-loop/3, /4). So when an
  add errors or times out, the consumer walks `D/name`: a file there with a
  `modTime` at or after the add started (to the second) means OpenViking
  stored this version, the 500-with-files case and the slow add, and it
  counts as delivered. An older file is the last version's, so a failed
  update is retried. Because `modTime` is to the second, an add waits for the
  second after the folder's newest file before it starts.
- The object is gone: a text key's file is deleted with `DELETE /api/v1/fs`,
  then each folder above it up to the mapped root is removed with
  `recursive=true`, but only when `fs/ls` with hidden files shows nothing in
  it but `.abstract.md` and `.overview.md`. Removal is checked by listing the
  parent, never by `fs/stat`, which answers 200 for a removed folder. An
  upload key's folder `D/name` is deleted with `recursive=true` once. It
  stays listed in `ls D` for good with no files (a ghost, and a tiled image's
  ghost keeps an empty `tiles/`), so a `D/name` with no file at any depth
  counts as gone and is never deleted again. Either way the key's record
  entry goes too. A recursive delete holds a lock that keeps every write out
  until it is done.

### Delivery record

The NATS key-value bucket `OV_SYNC_DELIVERED`, which the consumer creates at
start the way it creates the stream, holds one entry per bucket key: the
ETag last handled and its outcome.

- `delivered`, or `skipped` (blank, or text that is not UTF-8).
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

- A text key is present when its file exists, an upload key when `D/name`
  holds a file at any depth. Catch-up never looks inside a present upload
  folder, so tiles, previews and converted files are never touched.
- A missing key is sent through the same path as an event, unless the record
  has settled its version. A present key whose version is pending and due,
  such as a failed update over the old version's files, is sent the same
  way.
- A present key with no record entry is recorded as delivered without being
  sent, after a check under the key lock that the object is unchanged and
  OpenViking's copy is from a later second than it. That is how the first
  pass after the record arrived fills it. An older copy is left for its event.
- A folder that is not a wanted upload folder, holds no wanted URI below it
  and holds a file is deleted once with `recursive=true`, after a check under
  the tree lock that no key under it arrived since the listing. A folder's
  name decides nothing, so `.okf/`, `docs/` and `v1.2/` are folders like any
  other, and a ghost holds no file so it is deleted only once. Any other file
  no key wants is deleted on its own, after a check under its key lock that
  its object is still gone. Summaries are never touched.
- Record entries for keys the bucket no longer holds are dropped, so a key
  deleted while its event was lost and put back with the same bytes is sent
  again.

The OpenViking token is a Vault identity token minted from
`identity/oidc/token/openviking-ov-sync-consumer`, as hermes mints its own,
with `change_mode = "noop"` and read on every request. The S3 credential
comes from minio-go's web identity exchange under role
`arn:aws:iam::role/ov-sync-consumer`, as tempo does it.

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
| Blank objects, junk, and text that is not UTF-8 reach nothing, and junk copies go once | `TestBlankObjectSkipped`, `TestOSJunkFiltered`, `TestNonUTF8TextSkipped` |
| An upload streams, with its exact Content-Length | `TestUploadStreams` |
| A recorded version is not sent again, and the first pass seeds the record | `TestRecordedVersionNotResent`, `TestFirstPassSeedsRecord`, `TestCatchUpPrunesRecord`, `TestKVRecord` |
| A catch-up pass over an unchanged bucket sends nothing and never touches an accepted folder | `TestCatchUpSteadyState`, `TestCatchUpImages` |
| A ghost is deleted once, and folders are judged by contents | `TestCatchUpGhostDeletedOnce`, `TestCatchUpFoldersJudgedByContents` |
| One add per version across a timeout, a 500 with files and a race, and a failed update retries | `TestTimedOutAddNotResent`, `TestServerErrorWithFilesAccepted`, `TestCatchUpRacesEvent`, `TestFailedUpdateRetried`, `TestFailedUpdateSameSecond` |
| In-progress acks keep a slow event on one worker | `TestSlowAddSendsInProgress` |
| A deleted upload key's folder goes in one recursive delete | `TestEventDeletesUploadFolder` |
| Both roots deploy the same image | the justfile's tag check |
| The receiver owns the namespace and the service, restart attempts at least three, its template is noop | `cli/tests/test_seaweedfs_jobspec.py` |

The tests use an in-process NATS server and httptest fakes of S3 and
OpenViking, so they need no network.

## Related

- [SeaweedFS](/components/seaweedfs.md)
- [NATS](/components/nats.md)
- [The OpenViking service](/components/openviking-service.md)
- [Node placement](/nodes/placement.md)
