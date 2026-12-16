---
description: Where OpenViking runs, how its retrieval differs from stock, how callers authenticate with Vault tokens, and what its config guard asserts.
stale_after: 2027-01-19
sources:
  - resource: deployments/applications/services/openviking.hcl
  - resource: deployments/applications/services/openviking/ov.conf.json
  - resource: deployments/applications/services.tf
  - resource: deployments/infrastructure/oidc.tf
  - resource: deployments/infrastructure/identity.tf
  - resource: scripts/check_openviking_config.py
  - resource: deployments/infrastructure/variables.tf
  - resource: applications/ov-sync-consumer/internal/consumer/mapping.go
---

# OpenViking

A context store for agents, on radxa. Vectors go to Postgres,
blobs to SeaweedFS, embeddings and rerank through agentgateway to embark,
image and text summaries through agentgateway to Ollama Cloud. The browser surface is
ov-dash at `https://openviking.lab.orangecluster.nl`. The API takes only a
Vault identity token.

## What runs where

| Piece | Where |
|---|---|
| Job | `openviking` on radxa-dragon-q6a, port 1933, open to the edge, Prometheus, ov-dash and the node itself |
| CLI and agents | `https://openviking-api.lab.orangecluster.nl` |
| Vectors | Postgres `openviking` database, `openviking_v2` schema, pgvector |
| Blobs | SeaweedFS `openviking-v2` bucket, S3 on `192.168.2.29:8333` (Consul service `seaweedfs`), with a static key from Vault `default/openviking/seaweedfs` |
| Workspace | host volume `openviking_data_v2`, mounted at `/app/.openviking` |
| Old store, read-only backup | bucket `openviking`, schema `openviking`, volume `openviking_data`, unused since 2026-10-20. Only the backup and restore keys reach the bucket |
| Models | agentgateway, as `embark/embedding` and `embark/reranker` |
| Image and text summaries | agentgateway, as `ollama/inkling-2-small`, thinking off |
| Query planning | agentgateway, as `ollama/gemma4:31b` |

The image is derived, and building it is an operator step. See
`applications/openviking/README.md`.

## Content from the old store

Four trees under `viking://user/jasper/resources/` came across from the old
store: `clips/`, `blogs/` and `leo/` at the same keys, and `blog-scraper/`
merged into `blogs/`. Nothing else did. The one-off copy has run and its job
is gone. Decision 0022 in `.okf/decisions/` records how it worked.

## Retrieval: the job does not run `openviking-server`

It runs `python -m ov_ext`, a wrapper from our own `openviking_extensions`
repo. OpenViking offers no plugin hook, so the wrapper patches its retriever and
then starts the ordinary server. Two things change for anyone reading results:

- **A keyword leg.** Every search now also runs a lexical query against the
  Postgres full-text index and fuses the two rankings with reciprocal rank
  fusion. An exact identifier or acronym the embedding missed can now surface.
- **A diversity pass.** Maximal marginal relevance drops results that mostly
  repeat the one above them, so five near-identical documents no longer fill
  five of ten slots.

Fusion ranks by *position*, not by score, so a result's place in the answer no
longer tracks its cosine similarity. Do not read the ordering as a distance.

The knobs are in the jobspec's `env` block as `OV_RETRIEVAL_*`, pinned to the
package defaults rather than inherited. `scripts/check_openviking_config.py`
asserts the `command` and `args` that select the wrapper, because dropping
either one starts the stock server, which comes up healthy and answers every
search without both features.

Bodies are stored but not indexed: `store_content` is on, `keyword_fields` names
the five default columns, and the reasoning for that gap is in
`applications/openviking/README.md`.

The wrapper also runs reflection, an LLM pass over the `lab`/`jasper` scope with
`ollama/deepseek-v4.1-flash`, once an hour. Its `OV_REFLECT_*` settings are in
the same `env` block. A boot after an unclean stop runs that pass before the
server binds its port, which is why the liveness check allows up to an hour of
grace.

## Authentication: Vault is the identity

One layer, not two. A person logs into Vault, mints a short-lived JWT for
themselves, and OpenViking verifies it. No OpenViking password exists, and no
per-person API key is on the request path.

**Getting a token.** `vault login -method=userpass` returns a Vault token that
renews for as long as its TTL allows. From that session,
`vault read identity/oidc/token/openviking` mints an RS256 JWT that expires in
a month. Re-minting needs no browser, so the expiry costs nothing: a person
logs in when their Vault session lapses, not when the token does.

**What the server checks.** `auth_mode` is `oidc`. OpenViking fetches Vault's
discovery document and JWKS from
`https://vault.lab.orangecluster.nl/v1/identity/oidc` at request time, verifies
the signature, and compares `iss` and `aud` exactly. `aud` must equal the
identity-token role's `client_id`, `openviking`.

**Who the caller is.** The token carries two claims, `ov_account` and
`ov_user`, and OpenViking maps one field from each. They are separate because
they differ: the operator is user `jasper` inside account `lab`, and there is
no `lab/user/lab`. They come from the Vault entity's `ov_account` and
`ov_user` metadata, published by the role's template.

Why the claims come from metadata rather than the entity name or `sub`, and
what happens to an entity without them, is in
[OpenViking identity](../explanation/openviking-identity.md).

| Vault entity | Groups | `ov_account` | `ov_user` | Reaches |
|---|---|---|---|---|
| `operator` | `developer`, `admin`, app tiers, single-purpose groups such as `local-ov-sync` | `lab` | `jasper` | the whole cluster |

The operator, Hermes, leo-consumer, ov-sync-consumer and ov-ext reflection all
write as `lab`/`jasper`. `var.vault_openviking_consumers` is empty: a person
added there gets an entity in group `openviking-user` with their own user inside
`lab`. OpenViking isolates user scopes absolutely, so two users cannot read each
other's `viking://user/<name>` tree, while `viking://resources` belongs to the
account and is common to both.

`openviking-user` grants one thing: reading `identity/oidc/token/openviking`.
Vault issues that token for the calling entity only, so the grant cannot be
used to act as anyone else. The operator is not a member, because `developer`
already reaches that path through `identity/*`.

**Hermes mints its own token.** It authenticates to Vault with its Nomad
workload identity and reads a role whose template carries `lab`/`jasper`, so its
writes land in the same tree the operator sees. It holds no key.

The token reaches it through a loopback sidecar rather than its environment. A
running process cannot have its environment changed, and every read of an
identity-token path mints a NEW token, so rendering one into Hermes's env
restarted the task on every consul-template poll. The sidecar reads the token
from disk per request instead, and Hermes holds a constant endpoint.

## Summaries and query planning

The `vlm` block writes every summary: image descriptions, the per-file
summaries and each directory's `.overview.md` and `.abstract.md`. It points at
`ollama/inkling-2-small` through agentgateway, the same route as embedding and
rerank. OpenViking may use every model of `embark` and `ollama`.

Thinking is off through `extra_request_body: {"reasoning_effort": "none"}`.
OpenViking sends its own `reasoning_effort` only to OpenAI model names, and
Bifrost dropped `think: false`, so this key was the one that reached the model.
With thinking on, the model ran about five times slower and once spent its
whole token budget without answering.

Retrieval planning runs on `ollama/gemma4:31b` through the same gateway.
`query_planner` is optional and falls back to the `vlm` block when unset, so
leaving it out is legal and silent, and means planning runs on the vision
model at vision cost. The checker asserts it is set for that reason.

Which models accept an image, and why the checker pins that list, is recorded
in `.okf/practices/openviking-vision-models.md`.

## Synced repository files

`ov-sync-consumer` copies each mapped prefix of the `ov-sync` bucket into
`viking://user/jasper/resources/projects/<repo>/`. A file at `D/name` in the
bucket lands like this:

| File | In OpenViking |
|---|---|
| `.md .txt .json .yaml .yml .toml .py .js .ts` | the file itself at `D/name` |
| image | `D/name/name`, or a preview, a grid and `tiles/` under `D/name` for one over 4096 px |
| pdf, html, csv, sh, docx, xlsx, pptx, no extension | converted Markdown, `D/name/STEM.md` |
| drawio | `D/name/name.md` |
| svg | `D/name/STEM.png` |
| zip | its unpacked tree under `D/name` |
| empty or whitespace only | nothing, and a copy from before it was emptied stays |
| `.DS_Store`, `._*`, `Thumbs.db`, `desktop.ini`, `*.pyc`, `*.pyo`, `*.jsonl`, `*.log`, anything under `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `node_modules/`, `.venv/`, `.git/`, `.claude/` or `.terraform/` | nothing, and an earlier copy is deleted |

OpenViking 0.5.6 renames any path segment that holds whitespace before it
stores it, so `D/name` above is the renamed path. In such a segment each
character other than a letter, a digit, `_`, `-`, `.`, Latin-1 and Latin
Extended letters and signs (U+0080 to U+02AF) and the CJK, Cyrillic and
Arabic ranges becomes `_`, runs of
`_` merge, `_` and `.` go from both ends, and the result is cut to 50
characters, which can drop the extension. A Windows device name such as
`con` gets a leading `_`. A segment without whitespace stays as it is, and a
name holding `?`, a backslash or a `..` segment is refused:

| In the bucket | In OpenViking |
|---|---|
| `Week 1- Kickoff.md` | `Week_1-_Kickoff.md` |
| `sub dir/x.md` | `sub_dir/x.md` |
| `[ABC-1234] Shipping the quarterly report - TEAM BOARD.pdf` | `ABC-1234_Shipping_the_quarterly_report_-_TEAM_BOAR/` |
| `odd+[x]&y:z#1,2.png` | unchanged |

Two bucket files that rename to one path are not both sent: the one already
in OpenViking keeps it, or else the first by name, and the other is logged
as a collision. Each version of a file is sent once. A deleted folder stays
listed with no files. How the consumer decides all this is in
`.okf/components/ov-sync-consumer.md`.

## Observability

| Signal | Where it goes | How |
|---|---|---|
| Logs | OpenObserve's `nomad` stream | `alloy`, a Nomad system job, tails every alloc's stdout/stderr. No per-service config |
| Metrics | Prometheus on `192.168.2.47:9090` | `server.observability.metrics`, scraped from `192.168.2.50:1933/metrics` |
| Traces | Alloy on `127.0.0.1:4319`, which forwards to OpenObserve | `server.observability.traces`, OTLP gRPC |

Traces read `server.observability.traces`, NOT the `telemetry.tracer` block the
CLI config also declares. Only the first is wired: `telemetry/tracer.py` reads
`server_config.observability.traces` and logs one warning at startup when the
endpoint is empty, then exports nothing for the life of the process. Setting
the other block looks right and does nothing.

`metrics.enabled` alone is not enough either. It builds no exporter without
`exporters.prometheus.enabled`, and `/metrics` keeps returning 404. The checker
asserts both for that reason.

`/metrics` is the one OpenViking route with no auth dependency, so the
Prometheus job carries no credential. Every caller the firewall admits on 1933
can read it the same way, and so can the whole LAN if the old
`192.168.0.0/16` rule is still on the node: Terraform only adds firewall
rules, so that one has to be deleted by hand. That is the cost of enabling it,
recorded here because nothing else reports it.

## What the config guard asserts

`scripts/check_openviking_config.py` runs in pre-commit and asserts the config
values that fail silently: the embedding dimension, the vector backend, the
`custom_params` key allow-list, `keyword_fields`, the rerank target,
`auth_mode`, the four `server.oidc` values (issuer, audience, and the two claim
mappings with their fallbacks), the VLM's model, `reasoning_effort` and
`api_base`, the query planner's model and `api_base`, `metrics.enabled` and its
Prometheus exporter, and `traces.enabled` with its endpoint, which must be
Alloy's `127.0.0.1:4319`.

It reads one value outside that document: `OPENVIKING_WEB_STUDIO_DIR` in
`deployments/applications/services/openviking.hcl`, which must be
`/nonexistent`. Upstream strips the value and falls back to the packaged
bundle when the result is empty, so `""` remounts Studio while reading as
disabled. The guard checks the value for that reason, not just the name.

Two it used to assert are gone. Under `oidc` the plugin never consults
`server.root_api_key`, and nothing on the request path issues or verifies a
per-user key, so `encryption.api_key_hashing` governs nothing reachable. The
`auth_mode` assertion is what keeps both safe: a flip back to `api_key` fails
the guard before either matters again.

The dimension is **384**, measured against `embark/embedding` through the gateway.
A wrong value corrupts the collection without erroring, which is why the
checker asserts it rather than a comment recording it.

It does **not** measure anything about a running service. The checks that need
a deployment are in
[How to verify an OpenViking deployment](../how-to/verify-an-openviking-deployment.md).
