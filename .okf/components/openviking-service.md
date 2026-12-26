---
type: component
title: The OpenViking service
description: "How the openviking job is assembled: a hand-built derived image started as python -m ov_ext, ov.conf.json round-tripped through Terraform and filled by Nomad, a liveness and a readiness check sized off a measured 44-minute boot, and the pre-commit guard that asserts the settings which fail silently."
tags: [openviking, ov-ext, ov-postgres, nomad, config-guard, pre-commit]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: openviking-jobspec
    resource: deployments/applications/services/openviking.hcl
  - id: ov-conf
    resource: deployments/applications/services/openviking/ov.conf.json
  - id: openviking-dockerfile
    resource: applications/openviking/Dockerfile.openviking
  - id: openviking-justfile
    resource: applications/openviking/justfile
  - id: openviking-readme
    resource: applications/openviking/README.md
  - id: config-guard
    resource: scripts/check_openviking_config.py
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: alert-rules
    resource: deployments/applications/openobserve/alerts/cluster-health.json
  - id: pre-commit-config
    resource: .pre-commit-config.yaml
---

# The OpenViking service

OpenViking is the context store Hermes and people write memories and resources
into. It runs as job `openviking` on `radxa-dragon-q6a` (192.168.2.50), port
1933. The user-facing surface is `docs/reference/openviking.md`, how identity
works is `docs/explanation/openviking-identity.md`, and the database it adopted
is [the OpenViking database](/components/openviking-database.md). This page is
about how the job is built and what checks it.

The two-check health design, the config guard's hook, the five keyword
fields and the OpenViking alerts all landed in `a055dcf` (2026-09-27). This
page says where that commit changed what came before.

## The pieces and where they come from

| Piece | Where | Root |
|---|---|---|
| Jobspec | `deployments/applications/services/openviking.hcl` | applications |
| Config document | `deployments/applications/services/openviking/ov.conf.json` | applications |
| Image build | `applications/openviking/`: `Dockerfile.openviking`, `keep-paid-results.patch`, `justfile`, `README.md` | none, an operator step |
| `nomad_job.openviking`, `local.openviking_ov_conf` | `deployments/applications/services.tf` | applications |
| Secrets it reads: `default/openviking/{db,seaweedfs,root}` | `deployments/applications/secrets.tf` | applications |
| Model calls | the `llm-token-proxy` sidecar on 127.0.0.1:8094, see [agentgateway](/components/agentgateway.md) | applications |
| `openviking_data_v2` host volume (`openviking_data` kept, unmounted) | `deployments/infrastructure/services.tf` | infrastructure |
| Identity-token roles, the `openviking-user` group | `deployments/infrastructure/oidc.tf`, `identity.tf`, `machine_roles.tf` | infrastructure |
| Edge route `openviking-api.lab` | backend `ovapi` in `deployments/infrastructure/services/haproxy.hcl` | infrastructure |
| Alerts and dashboards | `openobserve/alerts/cluster-health.json`, `openobserve/alerts/retrieval-quality.json`, `openobserve/dashboards/openviking.json` | applications |
| Config guard | `scripts/check_openviking_config.py`, hook `openviking-config` | repo |

Apply infrastructure first. The job needs the host volume and the identity
roles, and within the applications root it `depends_on` the Postgres database
and a healthy agentgateway. `nomad_job.openviking` sets `detach = false`, so the apply
waits for the deployment rather than returning at registration.

## Content from the old store

The new instance started empty
([ADR 0021](/decisions/0021-openviking-starts-over-on-a-v2-store.md)). The
operator kept four trees from the old one, and a one-off storage copy and
re-index brought them across: clips, blogs and leo at the same keys, and
blog-scraper merged into `blogs/`
([ADR 0022](/decisions/0022-openviking-carry-over-copies-storage-and-re-indexes.md)).
The copy has run. Its job, storage user, key, script and tests were removed
once the operator signed off, so nothing in the cluster can still write
`openviking-v2` except OpenViking and the restore user.

## The image

The upstream image cannot run this config. `storage.vectordb.backend` names
`ov_postgres.adapter.PgVectorCollectionAdapter`, which OpenViking imports by
dotted path at startup, and upstream ships neither that package nor psycopg.
`Dockerfile.openviking` installs, with `--no-deps` into the venv's
site-packages, `ov-postgres` at `ov-postgres-v0.7.0` and `ov-ext` at
`ov-ext-v0.8.0` from `JasperHG90/openviking_extensions`, plus
`psycopg[binary,pool]==3.2.3`. `--no-deps` stops pip reinstalling OpenViking
and about 160 packages over the base image's locked venv. Both packages
refuse an OpenViking outside `>=0.5.6,<0.6` at startup, which is the check
`--no-deps` would otherwise skip.

`openviking-update-0-5` moved the base to OpenViking v0.5.6 on 2026-11-27.
On the first boot ov-postgres reconciles the context table: in one
transaction it adds the md5 and ACL columns and their indexes and installs a
guard trigger, and a failed reconcile stops the server from starting.
ov-ext's maintenance task then fills md5 for existing rows through VikingFS,
one process at a time, every 5 minutes. On 50,000 rows the reconcile took
0.62 s and the backfill 150 s (`spike:openviking-update-0-5/2`). ov-ext 0.8.0
dropped `OV_RETRIEVAL_RERANK_MAX_CALLS` and `OV_RETRIEVAL_RERANK_FINAL`,
because OpenViking 0.4.23+ does one recall and one rerank, and refuses to
start while either is set; `scripts/check_openviking_config.py` fails on
them.

The image also patches OpenViking itself, with
`keep-paid-results.patch`. OpenViking 0.5.6 takes two sidecar locks in
`openviking/storage/abstract_overview.py` with a 0 s wait. The first comes
after the overview model call, so a busy folder lock either dropped that
result or put the whole job back on the queue to pay for it again. On
2026-11-30 that, plus the upward refresh of every parent folder after a
change, kept Bifrost at 40 to 75 calls a minute for hours
(`spike:openviking-semantic-loop/1`, `/2`). The patch gives both calls a 30 s
wait, the Dockerfile dry-runs it so a moved base fails the build, and
`just verify` checks it is in. `vlm.max_retries` is 1 in `ov.conf.json`,
down from OpenViking's default of 3. The upward refresh itself is
OpenViking's design and is left alone.

The image also installs `opentelemetry-instrumentation-psycopg` and
`-dbapi` at 0.61b0, the `opentelemetry-instrumentation` version the base venv
carries, with `--no-deps` so its API and SDK 1.40.0 stay. They give a CLIENT
span per Postgres statement with `db.system=postgresql`, `db.name`,
`db.statement` (placeholders, never parameter values) and `net.peer.name`,
which is what fills OpenObserve's Infra > Databases page
([OpenObserve](/components/openobserve.md#the-databases-page)).
OpenViking's own `ov_postgres.*` spans are INTERNAL and carry no `db.*`
attributes, so they do not count. This step uses `pip --python
/app/.venv/bin/python`, not `--target`: `opentelemetry/` is a namespace
package the venv already holds, so `--target` skips it, or with `--upgrade`
replaces the folder and deletes the SDK (spike:openobserve-databases-view/1).
No code calls the instrumentation. The jobspec sets `PYTHONPATH` to the venv's
`opentelemetry/instrumentation/auto_instrumentation` folder, whose
`sitecustomize` wraps psycopg at start. The spans use the TracerProvider
OpenViking installs from `observability.traces` and leave through the same
Alloy exporter as its other spans. The trap: drop that env line and the
Databases page empties with nothing logged. The asyncio instrumentor logs one
harmless "already instrumented" line at start. Image `v0.5.6-3` carries this.

Both tags are pinned in `services.tf` (`openviking_base_image`,
`openviking_image`), and the `justfile` reads both lines, so the image built and
the image deployed cannot drift. The base is read rather than derived because it
is a different repository (`volcengine` against `jasperhg90`), and `just build`
refuses a `:latest` base. Nothing in CI builds it.

## The command bypasses the entrypoint

The jobspec sets `command = "/app/.venv/bin/python"` and
`args = ["-m", "ov_ext", ...]`. `ov_ext` patches OpenViking's retriever (the
keyword leg, the diversity pass) and runs reflection, then starts the ordinary
server. OpenViking has no plugin hook, so a wrapper process is the only way in
short of a fork. If either line goes, the image entrypoint starts the stock
server, which comes up healthy and quietly loses both features.

Naming the command also drops three things the entrypoint did. It wrote the
config, which the template already does. It polled `/health` for 120s and
failed the task if the server never bound, which nothing replaces except the
`OpenVikingDown` alert. And it honored `OPENVIKING_SERVER_*` variables, which
are now dead. The venv python is named rather than a console script because a
`--target` install puts scripts off `PATH` and stamps them with the wrong
interpreter.

## How the config reaches the task

`ov.conf.json` holds two kinds of placeholder. `${...}` tokens are filled by
Terraform's `templatefile` with the two addresses it discovers from Consul
(`${s3_endpoint}` for SeaweedFS's S3 port 8333, and Postgres). `templatefile`
errors on an unknown token, so a typo cannot reach the service.
`{{ $s3... }}` style tokens pass through untouched
and are filled by Nomad's template engine. `local.openviking_ov_conf` wraps the
result in `jsonencode(jsondecode(...))`, so a syntax error fails the plan.
Static addresses stay literal in the JSON so the guard can assert them.

In the jobspec, the template binds each of the four secrets to its own
variable. Nested `with secret` blocks would rebind the dot, and every
`.Data.data.*` would silently read the innermost secret. The template body is
live consul-template, so a comment inside it must not contain a doubled brace.
Reflection's Postgres DSN goes to its own file, `secrets/reflect-deltas.env`,
not the env block, because env is stored in the jobspec and printed by
`nomad job inspect`.

`server.root_api_key` is still rendered from `default/openviking/root`. Under
`auth_mode: "oidc"` the auth plugin never reads it. OV1's reflection records
that key as a credential added on a false premise, so it reads as live while
granting nothing.

## Task queues

A hung or failed background task changes no health check: `/health` and every
readiness metric stay green. On 2026-12-24 two tasks had been running and one
cancelling for days before anyone looked. Three warnings in
`cluster-health.json` cover this, with panels on the `OpenViking` dashboard:

| Alert | Fires when |
|---|---|
| `OpenVikingTaskStuck` | one type of task has been running or cancelling for an hour without a pause |
| `OpenVikingQueueErrors` | a job failed in a queue in the last 30 minutes |
| `OpenVikingQueueBlocked` | a queue has had work waiting for an hour and completed none |

- **An hour is far past normal.** The 7,563 successful queue jobs OpenViking had
  timed by 2026-12-24 took under 1,000 seconds each, waiting included. `fs_rm`
  has no queue, so nothing measures it. A bulk sync that keeps one type busy
  for an hour still sets off `OpenVikingTaskStuck`.
- **No alert reads `openviking_task_failed`.** It counts the tasks in one
  process's memory. A restart empties it, and old failures come back when the
  tasks are next read, which looks like new failures.
- **A counter starts at its first error**, where `increase` reads 0. The errors
  alert therefore also fires on a series that did not exist 30 minutes ago. In
  the 90 minutes after a restart it can miss a queue's first error.
- **Old errors look new after a gap.** The errors alert fires once for every queue
  with an error when OpenObserve first gets the counter, and after a gap of an
  hour or more in the metrics. On the first rollout, apply the infrastructure
  root, wait 30 minutes, then apply the applications root.
- **A failed task that never reached a queue raises no alert.** `fs_rm` is one.
  It shows in "Failed tasks by type" on the dashboard.
- **A dead `fs_rm` stays `running` for good.** One from 2026-12-01 had deleted its
  file and still read `running` on 2026-12-24. OpenViking 0.5.6 refuses to
  cancel that type and only expires finished tasks, so
  `OpenVikingTaskStuck` would repeat until the record itself is removed.
- **Compiles cannot run here.** They go through VikingBot (`--with-bot`), which
  supports no `oidc` login in 0.5.6 or 0.6.0. The error says to restart the
  gateway, which does not help.
- **Two alerts can overstate.** Time without samples counts as running, so a
  type busy before and after a long boot can set off `OpenVikingTaskStuck`. A
  queue's first success since a restart reads 0, so `OpenVikingQueueBlocked` can
  fire after exactly one.
- **`openviking_queue_processed_total` is no sign of progress.** It counts jobs put
  back on the queue and leaves out failed ones. The blocked alert counts
  `outcome="success"` instead.
- **`openviking_component_health{component="queue"}` has no alert.** It drops to 0
  when any queue has had an error since the server started and some work is
  open, so one old error makes a busy server look unhealthy.

## Health checks, sized off a measured boot

Before `a055dcf` there was one check, on `/ready`, with `check_restart` and a
60s grace.

- **`openviking alive`** probes `/health`, which answers from the process and
  reaches no backend. It is the only check that may restart the task, with
  `check_restart { limit = 4, grace = "60m" }`. A clean boot bound the port in
  115s. The boot after an unclean stop took 44m46s, because ov-ext's reflect
  sweep runs its LLM pass before the server binds. The old 60s grace killed at
  about 180s and turned one restart into a permanent loop.
- **`openviking ready`** probes `/ready` every 60s with a 15s timeout and has
  no `check_restart`. `/ready` dials SeaweedFS, Postgres, and agentgateway on
  to embark.
  A restart hanging off it killed healthy servers, and measurement put the
  stall inside OpenViking's own event loop, not the CPU quota (zero throttled
  periods) or the backends. Cycling the task repairs none of that.
- `restart` (3 attempts in 4h, `mode = "fail"`) is written out because a
  failing boot cycles in about 62 minutes, so the 30m default interval never
  counts three restarts and `mode = "fail"` never hands off to rescheduling.
- `update` (`healthy_deadline = "60m"`, `progress_deadline = "75m"`) is written
  out because the default 5m deadline marks a 44m46s boot as a failed
  deployment while the task is still coming up correctly.

Nothing routes on `/ready`: HAProxy's `ovapi` backend has its own check. The
alerts `OpenVikingNotReady` (a reachable service with a sick backend) and
`OpenVikingDown` (`up == 0` for 50m) replace the restart. The known gap, a
restart loop with fast boots, was recorded above those rules in Grafana's
alert file, which went with Grafana on 2026-12-11. The rules are now in
`deployments/applications/openobserve/alerts/cluster-health.json`, and
nothing there records the gap.

`resources` has `memory = 1536` and no `memory_max`, so 1536 is the cap.
Oversubscription was off until 2026-12-17, so the old `memory_max = 2560` was
never granted.

## Retrieval and reflection knobs

The `OV_RETRIEVAL_*` env vars restate ov-ext's defaults on purpose, so an
upstream default change cannot move retrieval without a commit here.
`OV_RETRIEVAL_MMR_LAMBDA` matters most: the diversity pass runs only below
1.0. The rerank pooling cap (20 documents, `OV_RETRIEVAL_RERANK_MAX_DOCUMENTS`)
came with `cb2854d` to
cut the fan-out to embark. A single search was measured fanning out to 30-37
embedding calls, and the jobspec says where that multiplier is not, so read
ov-ext at the pinned tag before tuning it. `OV_REFLECT_*` turn on hourly
reflection for account `lab`, user `jasper`, with the model
`ollama/deepseek-v4.1-flash` (`b832604`). A Postgres lock DSN template is
commented out.

`OPENVIKING_WEB_STUDIO_DIR = "/nonexistent"` unmounts Web Studio, which answers
without a token. See
[ADR 0009](/decisions/0009-openviking-has-no-browser-surface.md).

## The config guard

`scripts/check_openviking_config.py` asserts the settings that fail while the
service looks healthy. It reads `ov.conf.json` as JSON, so it can tell the
vector store's `backend` from the blob store's, which is declared first. It
reads two things from the jobspec: the Studio variable's value, and the
`command` and `args` that select `ov_ext`. `--self-test` checks the checker.
The list of assertions is in `docs/reference/openviking.md`.

Several constants tie it to other files and must move together:

- `EXPECTED_AUDIENCE` equals `local.openviking_audience` in
  `deployments/infrastructure/oidc.tf`, and `EXPECTED_ISSUER` equals what Vault
  advertises. Two roots, one literal each.
- `ALLOWED_CUSTOM_PARAMS` is read off `PgVectorParams` at the ov-postgres tag
  the Dockerfile pins. Moving the pin means re-deriving it.
- `VISION_MODELS` lists models measured to accept an image through Bifrost.
  See [Measure a vision model before OpenViking uses
  it](/practices/openviking-vision-models.md).
- `EXPECTED_KEYWORD_FIELDS` names five columns. From ov-postgres 0.3.0, leaving
  the key unset while `store_content` is on adds `content` and changes the index
  expression, and nothing re-keys an existing collection. `3ec5d1e` carried a
  sixth field, `content`, and `a055dcf` dropped it back to five. The live index
  has not been read back to confirm which one it carries.

The pre-commit hook `openviking-config` came with `a055dcf`. Before it,
nothing ran the script, and two settings drifted while it sat red: the module
name (`ov_retrieval`, renamed to `ov_ext`) and `keyword_fields`. The hook sets
`pass_filenames: false` and matches the jobspec, the JSON and the script, so a
commit touching any one checks the pair.

The guard is static. `scripts/ov_identity_probe.py` and
`docs/how-to/verify-an-openviking-deployment.md` are the runtime half.

## History

OV1 stood the service up and was not deployed inside the ticket. OV2 gave each
person an account and migrated nothing, so older content stays in `lab`. OV3's
Vault identity design was dropped from the loop and shipped outside it as
`5ab5e30` on 2026-09-07, with identity carried in two claims rather than the
entity rename the plan proposed. `d25daa7` removed the oauth2-proxy and Web
Studio. The account provisioner is gone because no admin route is reachable
under `oidc`, as the "NO ACCOUNT PROVISIONER" block in `services.tf`
explains.
On 2026-10-20 (`seaweedfs-cutover-openviking`) the blobs moved from MinIO to
SeaweedFS's `openviking` bucket on `orangepi4a`, restored from the GCS backup
by the `restore-s3` job (see [GCS backups](/components/gcs-backups.md)). The
tree and file hashes read back identical. The key is still static, now read
from `default/openviking/seaweedfs`, because the AGFS `s3fs` client builds its
credentials with no session token. Since `seaweedfs-cutover` the nightly
object storage backup (`backup-s3` since `minio-removal`) copies that bucket
from SeaweedFS to GCS.
[ADR 0007](/decisions/0007-openviking-static-key-has-no-claim-policy.md) covers
why the key is static (written for MinIO, and the reason still holds), and
[ADR 0008](/decisions/0008-openviking-rerank-goes-through-bifrost.md) the rerank
route.

On 2026-10-20 (`ov-fresh-instance`) OpenViking started over on bucket
`openviking-v2`, schema `openviking_v2` and volume `openviking_data_v2`, with
one account `lab` and one user `jasper`. The `openviking` storage user's policy
moved to the new bucket, so the same key cannot read or write the old one.
The old bucket, schema and volume stay as a read-only backup, and veerle's
consumer entry is gone. No account is created first, and schema
`openviking_v2` is created by hand before the first boot. The cutover order
is in `applications/openviking/README.md`, and the why in
[ADR 0021](/decisions/0021-openviking-starts-over-on-a-v2-store.md).

## Related

- [ov-dash](/components/ov-dash.md)
- [Hermes](/components/hermes.md)
- [Vault human identity](/components/vault-identity.md)
- [The HAProxy edge](/components/edge-proxy.md)

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `OV1-openviking-service` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `OV2-openviking-user-scoped-resources` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `OV3-openviking-vault-identity` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
