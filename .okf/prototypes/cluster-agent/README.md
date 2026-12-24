---
type: prototype
title: "A cluster agent in Go for a RISC-V board"
description: "A Go service, built and tested 2026-12-24 on emulated riscv64, with two A2A agents: one diagnoses the cluster from OpenObserve and remembers what it learned, the other watches for updates and proposes changes to this repository."
tags: [prototype, agents, a2a, riscv, go, openobserve, grafeo, hermes]
generated:
  by: claude-opus/5.6
  at: 2026-12-24T21:00:00Z
stale_after: 2027-06-24T21:00:00Z
sources:
  - resource: "deployments/infrastructure/services/alloy.hcl"
  - resource: "deployments/applications/services/agentgateway/gateway.yaml"
---

# A cluster agent in Go for a RISC-V board

One static binary of 39 MB can run two agents on a riscv64 board: one that
diagnoses the cluster and one that maintains this repository. Its tests pass on
emulated riscv64. It has not run on a board, with a real model or against the
cluster, and nothing deploys it.

## Question

Python agent frameworks are a poor fit for a small RISC-V board. Can an agent
in Go answer "why does openviking keep restarting?" for Hermes and others over
A2A, and also do what Dependabot does, but with the release notes read? The
board could be the one in
[Adding Orange Pi RV2](/proposals/riscv-worker-node.md).

## What was built

- **cluster-agent**, at `/`, answers questions from the logs and metrics in
  OpenObserve. It has no tool that changes the cluster.
- **localstack-maintainer**, at `/maintainer/`, compares the pinned versions with
  upstream releases, reads the release notes, files issues and opens draft pull
  requests. It never merges or applies.

They are two agents on purpose. Logs are private and this repository is public.
The agent that reads logs cannot publish. The one that publishes also reads
release notes from the internet, and it has no tool that reaches the cluster.

| File | Holds |
|---|---|
| `server.go` | the A2A server, who may call, and each caller's conversations |
| `agent.go` | the agent loop on Eino, and the diagnosing agent's instruction |
| `tools.go` | `search_logs`, `query_metrics` and the optional `nomad_status` |
| `memory.go`, `graph_*.go` | what cluster-agent learned, and the conversations |
| `maintainer.go` | the maintainer's instruction, its tools and their limits |
| `repo.go` | GitHub, and finding and moving version pins |
| `components.yaml` | the projects it watches, and which need a person |
| `hermes.go` | the A2A call to Hermes |
| `api.go` | the HTTP client, which reads its token file on every request |

## Results

Run on 2026-12-24. `results.txt` has the last run on emulated riscv64.

- **RISC-V works.** Eino and `a2a-go` are plain Go. Grafeo, the graph database, is
  Rust and publishes no riscv64 build, but its C library cross-compiles and links
  into the static binary.
- **The memory survives a kill.** A test program that wrote to Grafeo in the shape
  used here was killed 15 times in mid-write. All 5,179 saves it had confirmed
  were there afterwards. A power cut was not tested. That program is not here.
- **OpenObserve is enough.** The log and metric tools pass against the
  OpenObserve image the cluster runs, filled with invented lines. Nomad logs each
  task event at INFO, with exit codes and restarts, and Alloy ships the journal.
- **Updates are found.** A read-only run on this repository resolved all 23
  watched components and found 22 behind upstream.
- **Hermes needs one gateway change.** Its A2A client posts to the URL in the
  agent card, so it leaves its `llm-token-proxy` sidecar and has no token. With
  `a2a: {}` on the sidecar's route it works. This ran before the move to
  OpenObserve and was not repeated.

## What is missing

- A run with a real model, with embark and on a board.
- The similarity above which a fact counts as a repeat, 0.92, is a guess.
- Whether `notify_operator` reaches Telegram through Hermes.
- Gateway routes, logins for the board, a systemd service and a weekly timer.
- A narrow Hermes profile for the maintainer. A caller of Hermes gets its tools
  and memory, and the maintainer reads text from the internet.

## Run it

```sh
just test         # gofmt, go vet and the tests that need no Grafeo library
just grafeo       # Grafeo's C library for riscv64, once per version
just build        # a static linux/riscv64 binary
just test-board   # every test, on emulated riscv64
```

These need Docker. `cluster-agent` serves both agents. `cluster-agent maintain`
does one check for updates and exits, for a systemd timer.

Settings are environment variables. Required: `LISTEN_ADDR`, `PUBLIC_URL`,
`MAINTAINER_PUBLIC_URL`, `CALLERS_FILE` (`name:token` lines), `MODEL_URL`,
`MODEL`, `EMBEDDING_MODEL` (`embark/embedding`), `MEMORY_DIR`,
`GATEWAY_TOKEN_FILE`, `OPENOBSERVE_URL` (ends in `/api/default`),
`OPENOBSERVE_LOGIN_FILE` (`user:token`), `GITHUB_REPO`, `GITHUB_TOKEN_FILE` and
`HERMES_URL`. Optional: `DRY_RUN` (files nothing on GitHub, but still messages
Hermes), `NOMAD_URL` and `NOMAD_TOKEN_FILE`.

## What to know before building on it

- **Its OpenObserve login must not read traces.** They hold the raw prompts of
  every gateway caller. Grant the `nomad` and `journal` logs and the metrics.
- **`NOMAD_URL` turns on a fallback** for when OpenObserve or Alloy is down, or to
  see why a job is not placed. It needs `list-jobs`, `read-job` and `node` read.
  `read-job` also opens job specs, so the tool never returns one.
- **Logs go to the model.** agentgateway masks the secrets it recognizes and no
  others.
- **Conversations are kept apart by caller, facts are not.** A fact found for one
  caller can come back in an answer to another. The maintainer has no tool that
  reads them.
- **The model picks the facts and the code writes them.** A `Fact` is `ABOUT` jobs
  and nodes, `FROM` a session, and `SUPERSEDES` the fact it corrects. A task saves
  at most three, only about jobs and nodes that logged in the last three days.
  `facts.json` in `MEMORY_DIR` is a plain copy.
- **Without the embedding model**, recall works on words, and new facts get their
  vectors later. A change of model means clearing the vectors.
- **Only one process can open the graph.** `cluster-agent maintain` does not
  need it. A binary built without the tag `grafeo` refuses to serve.
- **The maintainer is held by code, not only by its instruction.** A run makes at
  most four writes. It cannot edit workflows, Vault roles, OIDC, secrets or its
  own code, and it cannot file a title twice.
- **It never sees text that strangers wrote** in issues. Anyone can open one.
- **`ask_hermes` and `notify_operator` are off** in a task that Hermes itself
  started, so that the two do not loop.
- **HAProxy, Redis, Postgres and Python images are not watched.** Their pins float
  on a tag such as `7-alpine`.
