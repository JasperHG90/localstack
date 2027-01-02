---
type: component
title: GCS backups
description: "Two periodic jobs on ubuntu copy Postgres (pg_dumpall, as the root user) and the five durable SeaweedFS buckets (openviking, openviking-v2, registry, models, datalake, with a read-only key) to a GCS bucket, both reading the same GCS key. A dispatched restore-s3 job writes one bucket back into SeaweedFS, proven on openviking and registry. Drift tests pin the bucket set, the restore's checks and the reference page's facts and run in the loop's pytest gate, not in pre-commit. Two OpenObserve log alerts fire when a job has not succeeded in 26 hours, and the Postgres dump has never been restored."
tags: [backup, gcs, postgres, minio, seaweedfs, nomad, vault, component]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: backup-postgres-jobspec
    resource: deployments/infrastructure/services/backup-postgres.hcl
  - id: backup-s3-jobspec
    resource: deployments/infrastructure/services/backup-s3.hcl
  - id: infra-storage
    resource: deployments/infrastructure/storage.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: backup-coverage-test
    resource: cli/tests/test_backup_coverage.py
  - id: restore-s3-jobspec
    resource: deployments/infrastructure/services/restore-s3.hcl
  - id: backup-alerts
    resource: deployments/applications/openobserve/alerts/backups.json
  - id: restore-s3-test
    resource: cli/tests/test_restore_s3.py
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: deploy-policy
    resource: deployments/infrastructure/machine_roles.tf
---

# GCS backups

What the jobs run, their images, schedules and GCS layout are in
`docs/reference/gcs-backups.md`. Why each job reads its own copy of a
credential is `docs/explanation/backup-job-credentials.md`. This page covers
how the parts connect and what the design does not protect against.

## The pieces

Everything but the two SeaweedFS keys is in the infrastructure root, one file
per subsystem:

- `storage.tf`: the GCS bucket (`var.gcs_backup_bucket`, 180-day delete
  rule), service account `localstack-backup`, `roles/storage.objectAdmin` on
  the bucket, and `google_service_account_key.backup`.
- `secrets.tf`: four KV entries under the jobs' own prefixes.
  `default/backup-postgres/postgres` copies `random_password.postgres_root`,
  and the three `.../gcs` entries (`backup-postgres`, `backup-s3`,
  `restore-s3`) hold the same decoded key JSON.
- `services.tf`: `nomad_job.backup_postgres`, `nomad_job.backup_s3` and
  `nomad_job.restore_s3`, with the Postgres and SeaweedFS node addresses
  passed in as literals.
- `machine_roles.tf`: the Nomad `deploy` policy carries `dispatch-job`, so
  a token holding that policy can dispatch `restore-s3`.
- `deployments/infrastructure/services/backup-postgres.hcl`,
  `deployments/infrastructure/services/backup-s3.hcl` and
  `deployments/infrastructure/services/restore-s3.hcl`.

The SeaweedFS keys come from the applications root, where the IAM provider
is. `storage.tf` creates the user `backup`, with `s3:GetBucketLocation`,
`s3:GetObject` and `s3:ListBucket` on the five durable buckets, and the user
`restore`, with `s3:*` on the same five. `secrets.tf` writes their keys to
`default/backup-s3/seaweedfs` and `default/restore-s3/seaweedfs`. The
infrastructure root applies first, so each job names its path as a string
rather than a resource. On a rebuild from scratch the backup and any dispatch
fail until the applications root has applied.

The Google provider authenticates with the operator's ADC, so an apply needs a
`gcloud` login on top of the usual Vault session.

## The Postgres credential is a copy of root

The copies exist because `nomad-workloads` lets a job read only its own
prefix. They scope the PATH, not the privilege: `backup-postgres` logs in as
the Postgres superuser `localstack`. The copy follows its source in the same
apply, because it references the same `random_password`. That is not enough,
since the server keeps its first password (see
[Postgres](/components/postgres.md)).

The object storage job was `backup-minio` and held the MinIO root key until
the cutover. It reads SeaweedFS with the `backup` user's key, which can list
and read the durable buckets and nothing else. `minio-removal` renamed
it `backup-s3` and moved its keys to `default/backup-s3/`, because a job with
a bare `vault {}` reads only its own path, and deleted the old job and the
MinIO root key copy.

R8 planned moving `backup-postgres` off root, and was still a stub when
`5b2ed1b` reset the loop. Its open question is whether `pg_dumpall` works at
all without superuser, since it dumps roles and their passwords.

The GCS key is a long-lived JSON key held in Terraform state and in three KV
entries. Rotating it means replacing `google_service_account_key.backup`.

## What is and is not covered

- `pg_dumpall` copies every database on the server, so a new database is
  covered with no edit. That is how `openviking` got covered.
- `rclone sync` copies five buckets: `openviking`, `openviking-v2`,
  `registry`, `models` and `datalake` (backup-durable-buckets, the first step
  of the SeaweedFS migration, which restores from this copy). A sixth,
  `mlflow`, was synced from `mlflow-tracing` until `mlflow-removal` dropped
  the bucket. Its last copy stays under `minio/mlflow/` until the 180-day
  rule deletes it. Each sync runs
  even if an earlier one failed, and any failure fails the task. Before this
  change the sync ran with no flags, which drops OpenViking's zero-byte
  directory keys, so copies made before 2026-10-20 have no empty directories.
  The first run with the marker flags (2026-10-20) restored them, and a
  per-key comparison found every MinIO file and directory in GCS
  (`spike:backup-durable-buckets/3`). Logs and traces (`openobserve`, 30
  days) and `ov-sync`, which CI and ovsq rebuild from their sources,
  have no off-site copy. Two MinIO buckets of retired services, among them
  `mlflow-artifacts`, were not carried over.
- Since 2026-10-20 the sync reads SeaweedFS, where OpenViking and the
  registry write, and keeps the `minio/<bucket>/` prefixes so the history
  carries on (`seaweedfs-cutover`). Its first run from SeaweedFS exited 0,
  and so did its first run as `backup-s3`. The prefix is the one MinIO name
  left in the jobspec on purpose.
- `openviking-v2` has its own line and its own prefix,
  `minio/openviking-v2/`, since `ov-fresh-instance` (2026-10-20). It must
  never sync into `minio/openviking/`: `rclone sync` deletes at the
  destination, so the new bucket would erase the old one's copy.
  `cli/tests/test_ov_fresh_instance.py` checks that no other bucket writes
  that prefix. The old `openviking` bucket has no writer now and is kept as a
  backup ([ADR 0021](/decisions/0021-openviking-starts-over-on-a-v2-store.md)).
- No other host volume is copied: NATS JetStream, OpenViking's workspace,
  hermes, embark, Prometheus and the acme state included. Nor is
  Vault's Consul storage. See [Host volumes](/components/host-volumes.md).

## Restoring a bucket

`restore-s3` is a parameterized batch job on ubuntu, run once per bucket with
`nomad job dispatch -meta bucket=<name> restore-s3`. It copies
`gcs:<backup bucket>/minio/<name>/` into SeaweedFS bucket `<name>` with
`--create-empty-src-dirs --gcs-directory-markers --s3-directory-markers`,
runs `rclone check`, then lists every directory under the GCS prefix and
fails if any is missing on SeaweedFS. That last step exists because
`rclone check` passes with every directory marker missing
(`spike:seaweedfs-cutover-openviking/2`). A bucket with no prefix under
`minio/` was empty when backed up, so the run prints "nothing to restore"
and exits 0.

The exit code says what failed: 1 the copy, 2 the check, 3 a directory
missing on SeaweedFS or its listing, 4 the GCS listing, 5 a bucket other than
the durable ones, checked first so a typo cannot pass as "nothing to
restore". No listing is piped into another
command, so a failed listing cannot hide behind the next command's status. The
job neither retries nor reschedules.

It moved `openviking`, `models` and `datalake` on 2026-10-20 (the last two
empty): stop OpenViking, force `backup-minio`, dispatch per bucket.
OpenViking's tree and file hashes read back identical before and after
(`spike:seaweedfs-cutover-openviking/3`). It moved `registry` on the same
day: stop the registry, force the backup, dispatch, then delete the
725 `dir/` markers the restore wrote (see the trap below) before starting the
registry again. All 33 tags read back unchanged
(`spike:seaweedfs-cutover-registry/2`).

## The enforcer, and its reach

`cli/tests/test_backup_coverage.py` pins the set of SeaweedFS buckets in
`backup-s3.hcl` to the durable ones, each to a key of
`local.buckets` in `deployments/applications/storage.tf`, pins each GCS
prefix to the same name, and checks that every sync records its failure,
because `rclone sync` against a missing bucket does not fail loudly.
It also pins the reference page's provider version, node constraints, per-task
CPU and memory, crons and images to the sources. Each parser fails if it
finds nothing, and the doc checks bind figures to their task: a reviewer
swapped the `pgdump` and `upload` figures and a section-wide check stayed
green, and that pair is the one that had drifted before.

`cli/tests/test_restore_s3.py` pins the restore job's parts that make a
restore complete: the `bucket` parameter, the marker flags on the copy, the
exits on a failed check and on a missing directory, its two Vault paths, and
the `restore` user's write grant on the durable buckets only. It also pins
OpenViking's config to the SeaweedFS endpoint and key.

`just pre_commit` runs ruff and mypy over `cli/` but not pytest, so a plain
commit does not run this test. The loop runs it: since `5b2ed1b` its gates in
`.loop/config.toml` are `just pre_commit` and `uv run --directory cli pytest`,
so every ticket's stamp runs it. Nothing checks the Vault paths, the GCS
bucket, the host literals, or that a backup can be read back.

## Traps

- **A stuck child blocks every later run.** With `prohibit_overlap = true`, a
  child that cannot place stays pending and every later night is skipped.
  `backup-postgres` was pinned to firebat, where Postgres had taken the CPU,
  and no backup ran for about two months (4b0af46). They then ran on
  radxa-dragon-q6a, where Nomad ran out of memory: every run from
  2026-12-10 sat pending on "Dimension memory exhausted", four nights were
  missed, and nothing alerted. On 2026-12-14 all three backup jobs moved to
  ubuntu. They reach the services over the LAN. Keep them off the nodes that
  host what they copy.
- **Failures are hard to see in Nomad.** With the operator's token, the
  Nomad ACL returned 403 on the query that lists a periodic job's children
  (gcs-backups-doc-to-runbook). Since 2026-12-14 both jobs print start and
  done lines to the `nomad` log stream in OpenObserve, and the alerts
  `BackupPostgresMissed` and `BackupS3Missed` fire when a job's success line
  is missing for 26 hours (spike:backup-missed-alert/1). Without Alloy on
  ubuntu the line does not arrive, so they fire after a good run too. Then
  `AlloyDown` fires for ubuntu, or did and cleared since the run. A run's first lines
  carry no `nomad_job`, so search on the text.
- **A failed dump uploaded as success, until 2026-12-14.** The `pgdump`
  command ran `pg_dumpall ... | gzip > file` under `/bin/sh -c` with no
  `pipefail`, so the task's exit code was gzip's. It now runs under bash with
  `pipefail`.
- **The 180-day rule and the mirror.** The lifecycle rule deletes objects by
  age, and each `minio/<bucket>/` prefix is a mirror, not a series. An object older than
  180 days in GCS is deleted there and re-uploaded by the next sync, so it has
  no off-site copy for up to a day.
- **Floating image.** Both jobs run `rclone/rclone:latest`.
- **Staging is on ubuntu.** The dump is written to the allocation directory on
  ubuntu's SD card before upload, so a very large database needs that much
  free disk there.
- **Directory markers differ by bucket.** A flagged sync onto an existing
  copy writes markers only for empty directories (93 for `openviking`), while
  a first flagged copy writes one per directory: `registry` has 725 markers
  in GCS and no directory keys in MinIO. A restore with
  `--s3-directory-markers` creates all 725 as zero-byte `dir/` keys
  (`spike:backup-durable-buckets/3`). The registry never had them, so after
  its restore they were deleted to leave the bucket as MinIO held it. A
  future `registry` restore needs the same cleanup. `openviking` keeps its
  markers, because OpenViking stores directories that way.
- **Names with LF or CR.** rclone's GCS encoding stores them as U+240A and
  U+240D, so a listing compared by hand shows them as mismatches. rclone
  decodes them back on restore.
- **Only the bucket restore is proven.** `restore-s3` brought `openviking`
  back with identical tree and file hashes, and `registry` back with every
  tag unchanged. No Postgres dump has been read
  back, and no job restores one.
- **The restore copies, it does not sync.** `rclone copy` leaves any object
  already in the SeaweedFS bucket that GCS lacks, and `rclone check` then
  fails the run with exit 2. Restore into an empty bucket.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- commit `4b0af46`
- loop ticket `backup-durable-buckets` (its plan, spikes and verdicts are under `.loop/`)
- loop ticket `seaweedfs-cutover-openviking` (its plan, spikes and verdicts are under `.loop/`)
- loop ticket `seaweedfs-cutover-registry` (its plan, spikes and verdicts are under `.loop/`)
- loop ticket `seaweedfs-cutover` (its plan, spikes and verdicts are under `.loop/`)
- commit `be88f27e`, which moved the daily bucket backup to `openviking` (its ticket's plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `gcs-backups-doc-to-runbook` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R8-rollout-postgres-root-consumers` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
