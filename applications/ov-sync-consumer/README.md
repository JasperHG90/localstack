# ov-sync-consumer

ov-sync-consumer keeps OpenViking in step with the SeaweedFS bucket
`ov-sync`. CI and the operator's ovsq upload files there under
`<owner>/<repo>/`, and this binary writes each change to
`viking://user/jasper/resources/...` and deletes what left the bucket.

One Go binary has two long-running subcommands, and a one-shot `backfill`
(below):

- `receiver` runs as a sidecar in the `seaweedfs` job. It takes SeaweedFS's
  filer webhook on `127.0.0.1:20500`, checks its bearer token and publishes
  the raw event to the NATS JetStream subject `ovsync.events`.
- `consumer` runs on radxa as `nomad_job.ov_sync_consumer`. It reads the
  stream `OV_SYNC`, fetches each object from SeaweedFS and sends it to
  OpenViking. A catch-up pass every 15 minutes repairs lost events.

The consumer also turns pushes into memories. For a push that changes
`.okf/` Markdown, the openviking-sync action writes
`<owner>/<repo>/_state/pushes/<sha>.json`: the commit subject and, per file,
its diff, its whole text, or that it was deleted. A worker only marks that
manifest as queued in the delivery record. One push goroutine
(`internal/consumer/push.go`) sends the queued manifests one at a time as
OpenViking sessions of at most 70 KB of message text, with only entity
memories turned on, and waits for each commit's extraction task. Each
message cites its file's `viking://` URI, so the memories link to the files.
A failed send waits out the same backoff as a failed file, and catch-up
queues a manifest whose event was lost.

How it works in detail, and why it is shaped this way, is in
[the component page](../../.okf/components/ov-sync-consumer.md),
[ADR 0026](../../.okf/decisions/0026-repo-docs-reach-openviking-through-a-webhook-receiver-a-jetstream-queue-and-a-consumer.md)
and
[ADR 0039](../../.okf/decisions/0039-ov-sync-uploads-every-non-text-file-into-a-folder-it-owns-and-sends-each-version-once.md).

## Architecture

```mermaid
C4Context
    title System Context diagram for ov-sync-consumer

    Person(operator, "Operator", "Syncs local folders with ovsq and maps prefixes in Terraform.")
    System_Ext(ci, "GitHub Actions", "The openviking-sync workflow in each onboarded repository.")
    System(ovsync, "ov-sync-consumer", "Mirrors the ov-sync bucket into OpenViking.")
    System_Ext(seaweedfs, "SeaweedFS", "S3-compatible object store holding the ov-sync bucket.")
    System_Ext(nats, "NATS JetStream", "Message broker and key-value store.")
    System_Ext(openviking, "OpenViking", "Context store that agents search.")
    System_Ext(vault, "Vault", "Mints the identity tokens the consumer signs in with.")

    Rel(ci, seaweedfs, "Uploads docs/ and .okf/ to", "S3/HTTP")
    Rel(operator, seaweedfs, "Uploads local folders with ovsq to", "S3/HTTP")
    Rel(seaweedfs, ovsync, "Sends filer events to", "Webhook/HTTP")
    Rel(ovsync, nats, "Queues events and records deliveries in", "NATS")
    Rel(ovsync, seaweedfs, "Reads objects from", "S3/HTTP")
    Rel(ovsync, vault, "Gets an OpenViking token from", "Nomad template")
    Rel(ovsync, openviking, "Writes, uploads and deletes files in, and sends push sessions to", "JSON/HTTP")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

Gray boxes are systems this module does not own. Arrows point the way the
call goes.

```mermaid
C4Container
    title Container diagram for ov-sync-consumer

    System_Ext(seaweedfs, "SeaweedFS", "Object store. The filer sends webhooks, the S3 API listens on 8333.")
    System_Ext(openviking, "OpenViking", "Context store, REST API.")
    System_Ext(vault, "Vault", "Identity tokens via the Nomad workload identity.")

    ContainerQueue_Ext(stream, "OV_SYNC", "NATS JetStream stream", "Holds events on ovsync.events, and dead events on ovsync.dead.")
    ContainerDb_Ext(record, "OV_SYNC_DELIVERED_V2", "NATS key-value bucket", "One entry per bucket key: the ETag handled, its outcome and where it landed.")

    System_Boundary(ovsync, "ov-sync-consumer") {
        Container(receiver, "receiver", "Go, sidecar in the seaweedfs job", "Checks the webhook's bearer token and publishes each event with a deduplicating Msg-Id.")
        Container(consumer, "consumer", "Go, Nomad job on radxa", "Maps bucket keys to OpenViking URIs, sends each version, sends push manifests as memory sessions, runs catch-up every 15 minutes.")
    }

    Rel(seaweedfs, receiver, "Sends filer events to", "Webhook/HTTP, 127.0.0.1:20500")
    Rel(receiver, stream, "Publishes events to", "NATS")
    Rel(consumer, stream, "Fetches events from", "NATS")
    Rel(consumer, record, "Reads and writes delivery outcomes in", "NATS KV")
    Rel(consumer, seaweedfs, "Lists and reads objects from", "S3/HTTP with STS credentials")
    Rel(consumer, vault, "Gets its OpenViking identity token from", "Nomad template")
    Rel(consumer, openviking, "Writes text, uploads other files, deletes paths, commits push sessions in", "JSON/HTTP")

    UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

Gray boxes are outside this module. The stream and the key-value bucket
live on the lab's NATS server, the external NATS JetStream system of the
context diagram. The consumer creates both at start.

## Work on it

Recipes in this folder's `justfile`. Go runs in the pinned `golang` image, so
no local Go is needed.

| Recipe | Does |
|---|---|
| `just test` | `go vet` and every test |
| `just test-one NAME` | one test, failing unless it ran and passed |
| `just build` | the arm64 image |
| `just push` | push the image to ghcr.io |
| `just release` | build, then push |
| `just golden` | regenerate the storage-name golden table inside the OpenViking image |
| `just anonymize PATH` | rewrite `internal/consumer/testdata/real_keys.txt` from a key list kept outside the repo |

The image tag is the `ov_sync_consumer_image` line in
`deployments/applications/services.tf`. The infrastructure root must pin the
same tag, and `build` and `push` refuse when the two differ. The commit gate
runs the same vet and tests through the `ov-sync-consumer-go` prek hook.

## Backfill

Push sessions only cover `.okf/` changes from their deploy on. To send the
knowledge written before then, run the one-shot `backfill` subcommand once
per repository, inside the consumer's allocation so it has the consumer's
environment. The image has no shell, so call the binary by path:

```
alloc=$(nomad job allocs -t '{{range .}}{{if eq .ClientStatus "running"}}{{.ID}}{{end}}{{end}}' ov-sync-consumer)
nomad alloc exec -task consumer "$alloc" /ov-sync-consumer backfill JasperHG90/localstack/ /alloc/data/memories-backup-1
```

It first copies the user's memory tree, `viking://user/jasper/memories/`,
into the backup folder, which must not exist yet, and sends nothing if that
copy fails. Then it sends the `.okf/` Markdown under the prefix, `index.md`
left out, as push-style sessions: one per top-level `.okf/` folder plus one
for the files directly in `.okf/`, each split at 70 KB, one after another.
The delivery record keeps each chunk, so a rerun sends only what did not go.
It deletes nothing.

The backup is the way back if the merge into existing memories goes wrong.
Restoring it is manual. Fetch it before the allocation is replaced, with
`nomad alloc fs "$alloc" alloc/data/memories-backup-1/...` file by file, or
by copying `/opt/nomad/data/alloc/<alloc>/alloc/data/memories-backup-1` on
radxa. The deployed image must be one built after v0.3.0, which has no
`backfill`. Details are in
[the component page](../../.okf/components/ov-sync-consumer.md#backfill).

## Where it runs

| Part | Defined in |
|---|---|
| Receiver | task `receiver` in `deployments/infrastructure/services/seaweedfs.hcl` |
| Consumer | `deployments/applications/services/ov-sync-consumer.hcl`, `nomad_job.ov_sync_consumer` |
| Prefix map (bucket prefix to OpenViking folder) | `prefixes` in `nomad_job.ov_sync_consumer`, `deployments/applications/services.tf` |
| Repositories allowed to upload | `vault_ci_callers` with `ov_sync = true`, `deployments/infrastructure/variables.tf` |

To add a repository, see
[How to sync repository folders to the ov-sync bucket](../../docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md).
