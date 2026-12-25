# cluster-maintainer

Two agents that look after the cluster, as two programs that share no
credential. Nothing deploys them yet.

- **diagnostician** answers questions such as "why does openviking keep
  restarting?" from the logs and metrics in OpenObserve. It changes nothing and
  remembers confirmed causes in a Grafeo graph.
- **maintainer** compares pinned versions with upstream releases, reads the
  release notes, files issues and opens draft pull requests on this repository.
  It never merges.

They are apart because logs are private and this repository is public. Each
refuses to start when it finds the other's credentials. Hermes may ask the
diagnostician, and the maintainer refuses it, since a caller that can read logs
could carry them into a public issue.

## Architecture

Who uses the system, and what it talks to. Orange is this system, grey is outside
the lab, and white is the lab's own. A dotted arrow is optional.

```mermaid
---
title: System Context diagram for the cluster maintainer
---
flowchart TB
  op["Operator<br/>[Person]<br/>Runs the homelab, merges every pull request"]
  hermes["Hermes<br/>[Software System]<br/>The operator's assistant"]
  sys["Cluster maintainer<br/>[Software System]<br/>Diagnoses the cluster and proposes repository updates"]
  gw["agentgateway<br/>[Software System]<br/>Serves the language and embedding models"]
  oo["OpenObserve<br/>[Software System]<br/>Holds private logs and metrics"]
  nomad["Nomad<br/>[Software System]<br/>Schedules the cluster's jobs"]
  gh["GitHub<br/>[External Software System]<br/>Holds the public repository and upstream releases"]
  op -- "Asks for diagnoses and update checks<br/>[A2A over HTTP]" --> sys
  hermes -- "Asks for diagnoses only<br/>[A2A over HTTP]" --> sys
  op -- "Reviews and merges pull requests on<br/>[HTTPS]" --> gh
  sys -- "Requests completions and embeddings from<br/>[JSON/HTTPS]" --> gw
  sys -- "Queries logs and metrics from<br/>[SQL and PromQL/HTTPS]" --> oo
  sys -. "Reads job state from, if configured<br/>[JSON/HTTPS]" .-> nomad
  sys -- "Reads the repository and releases from, files issues and draft pull requests on<br/>[REST/HTTPS]" --> gh
  classDef scope fill:#a84f00,color:#fff,stroke:#6b3200
  classDef ext fill:#666,color:#fff,stroke:#333
  classDef lab fill:#fff,color:#000,stroke:#333
  class sys scope
  class gh ext
  class op,hermes,gw,oo,nomad lab
```

Inside it, each agent has a proxy of its own. The colors mean the same.

```mermaid
---
title: Container diagram for the cluster maintainer
---
flowchart TB
  op["Operator<br/>[Person]<br/>Runs the homelab"]
  hermes["Hermes<br/>[Software System]<br/>The operator's assistant"]
  subgraph sys ["Cluster maintainer [Software System]"]
    diag["Diagnostician<br/>[Container: Go, sandboxed]<br/>Finds causes in logs and metrics.<br/>Holds the OpenObserve login"]
    maint["Maintainer<br/>[Container: Go, sandboxed]<br/>Proposes updates, as a server or one check.<br/>Holds the GitHub token"]
    db[("Memory<br/>[Container: Grafeo files]<br/>Confirmed causes and conversations")]
    dpx["Diagnostician's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
    mpx["Maintainer's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
  end
  oo["OpenObserve<br/>[Software System]<br/>Holds private logs and metrics"]
  nomad["Nomad<br/>[Software System]<br/>Schedules the cluster's jobs"]
  gw["agentgateway<br/>[Software System]<br/>Serves the language and embedding models"]
  gh["GitHub<br/>[External Software System]<br/>Holds the public repository and upstream releases"]
  hermes -- "Asks for a diagnosis<br/>[A2A over HTTP]" --> diag
  op -- "Asks for a diagnosis<br/>[A2A over HTTP]" --> diag
  op -- "Asks for an update check<br/>[A2A over HTTP]" --> maint
  op -- "Reviews and merges pull requests on<br/>[HTTPS]" --> gh
  diag -- "Reads and writes causes and conversations in<br/>[embedded C library]" --> db
  diag -- "Sends every outgoing request through<br/>[HTTP proxy, Unix socket]" --> dpx
  maint -- "Sends every outgoing request through<br/>[HTTP proxy, Unix socket]" --> mpx
  dpx -- "Forwards log and metric queries to<br/>[HTTPS]" --> oo
  dpx -. "Forwards job state reads to, if configured<br/>[HTTPS]" .-> nomad
  dpx -- "Forwards completion and embedding requests to<br/>[HTTPS]" --> gw
  mpx -- "Forwards completion requests to<br/>[HTTPS]" --> gw
  mpx -- "Forwards repository and release reads, issues and draft pull requests to<br/>[HTTPS]" --> gh
  classDef scope fill:#a84f00,color:#fff,stroke:#6b3200
  classDef ext fill:#666,color:#fff,stroke:#333
  classDef lab fill:#fff,color:#000,stroke:#333
  class diag,maint,db,dpx,mpx scope
  class gh ext
  class op,hermes,gw,oo,nomad lab
```

An orchestrator agent that both report to is planned and not drawn.

| Path | Holds |
|---|---|
| `cmd/` | the two programs, `proxy`, their only way out, and `fakes`, which plays the outside world on a laptop |
| `internal/diagnostician` | the log and metric tools, and the memory |
| `internal/maintainer` | the GitHub tools and their limits, and `components.yaml` with the versions it watches |
| `internal/sandbox` | the limits a program puts on itself, and the attacks that test them |
| `internal/server` | who may call over A2A, the protocol agents use to call each other |
| `internal/agent`, `internal/api`, `internal/secrets`, `internal/settings` | the parts both use |

## Sandbox

Each program opens its listener and then gives up, for as long as it runs:

- every file outside the folders of its `*_FILE` settings, `MEMORY_DIR` and the
  public certificates
- starting another program
- every new internet socket, so it cannot look up a name either

It reaches the outside only through `proxy`, over the Unix socket at
`PROXY_SOCKET`. The proxy passes HTTPS and plain HTTP to the hosts in its
`ALLOWED_HOSTS` and logs what it refuses. Run one proxy per program.

The sandbox does not limit Unix sockets, so every other one in the container is a
second way out. Mount none, and check what the scheduler mounts by itself.

This needs Linux 6.7 or newer (Landlock ABI 4). On an older kernel the programs
refuse to start. ADR 0070 says why.

Run the images with a read-only file system, no capabilities and
`no-new-privileges`, as `images_test.py` does. They run without root already.

## Run it on your machine

You need Docker with Compose, `just`, and Linux 6.7 or newer under Docker.

```sh
just ask "why does web restart?"   # build, start and ask the diagnostician
just check                         # one update check, printing what it would file
just logs -f                       # follow every program
just down                          # stop. `just down -v` also wipes the memory
```

These are the images a node would run, with their sandbox on. A program called
`fakes` plays OpenObserve, GitHub and the model, so this needs no credential and
reaches nothing outside. The fake model follows a script and ignores your question.

Put `mode=live` first to use the real model, logs and repository:

```sh
just mode=live ask "is anything unhealthy right now?"
just mode=live check
just mode=live down
```

Nobody has had an answer in live mode yet: it has only been tried up to the login.

Live mode files nothing on GitHub: `DRY_RUN` is always set, and the maintainer
prints each issue and pull request instead. It has a memory of its own, apart from
the fakes' one. Your question and the log lines it finds go to the model that
`compose.live.yaml` names. Put these files in `local/live/`, which git ignores:

| File | Holds |
|---|---|
| `diagnostician/gateway-token`, `maintainer/gateway-token` | the output of `vault read -field=token identity/oidc/token/agentgateway-operator`, which lasts a day, or a virtual key. A Vault login token is refused |
| `diagnostician/openobserve-login` | `user:password` of an OpenObserve user that cannot read traces. The built-in `viewer` role can, so it will not do |
| `maintainer/github-token` | a fine-grained GitHub token that can only read this repository |

The riscv64 images are not tested here, since the emulator has no Landlock.

## Test

```sh
just test          # format check, vet and every test that needs no Grafeo library
just test-memory   # the diagnostician's tests with its real memory
just test-sandbox  # builds the images and tries to break out of them
just test-local    # runs the system against the fakes, from question to answer
just test-filter   # the seccomp filter on arm64, amd64 and riscv64, emulated
```

All need Docker, and `test-sandbox` and `test-local` need `python3` too. The
pre-commit hook `cluster-maintainer-go` runs the first set. It does not compile
`graph_grafeo.go`, so run `just test-memory` after a change to the memory,
`just test-sandbox` after a change to the sandbox or an image, and
`just test-local` after a change to the compose files. `components.yaml` and
`cmd/fakes/world.go` list the same pins, and a test fails when they differ.

`just images` builds the three images, and `just images linux/riscv64` builds them
for a RISC-V board. The first riscv64 build compiles Grafeo, which takes minutes.
`just grafeo` and then `just test-board` run the diagnostician's tests on emulated
riscv64. The emulator has neither Landlock nor seccomp, so the riscv64 sandbox is
untested until it runs on a board.

## Settings

Environment variables. Files hold credentials, so that they can be replaced
while a program runs.

| Program | Required | Optional |
|---|---|---|
| both | `LISTEN_ADDR`, `PUBLIC_URL`, `CALLERS_FILE` (`name:token` lines), `MODEL_URL`, `MODEL`, `GATEWAY_TOKEN_FILE`, `PROXY_SOCKET` | |
| diagnostician | `EMBEDDING_MODEL`, `MEMORY_DIR`, `OPENOBSERVE_URL` (ends in `/api/default`), `OPENOBSERVE_LOGIN_FILE` (`user:password`) | `NOMAD_URL`, `NOMAD_TOKEN_FILE` |
| maintainer | `GITHUB_REPO`, `GITHUB_TOKEN_FILE` | `DRY_RUN` (prints what it would file, and files nothing), `GITHUB_API_URL` and `GITHUB_ARCHIVE_URL` (another address needs `DRY_RUN`) |
| proxy | `PROXY_SOCKET`, `ALLOWED_HOSTS` (`host:port` entries joined by commas) | |

`maintainer check` does one check for updates and exits. It needs neither
`LISTEN_ADDR`, `PUBLIC_URL` nor `CALLERS_FILE`.

## Know before you change it

- A program may read the whole folder of each `*_FILE` setting. Keep nothing else
  there.
- The proxy's socket folder must hold nothing but the socket, and no other
  container may share it: a socket passed over it would skip the limits.
- Grafeo gets a fixed 256 MiB (`memoryLimit`), because inside the sandbox it
  cannot see the container's limit.
- The OpenObserve login must not read traces. They hold the raw prompts of every
  gateway caller.
- What the diagnostician tells Hermes can still be published by Hermes, which has
  a GitHub token of its own.
- The maintainer may move a watched version, and edit Markdown under `docs/`.
  Anything else it files as an issue. Job files stay out: a job's name decides
  which secrets it may read.
- The maintainer's conversations end when it stops.
- A new part both programs import must not bring in either agent's package.
  `programs_test.go` checks the imports.
