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

| Path | Holds |
|---|---|
| `cmd/` | the two programs |
| `internal/diagnostician` | the log and metric tools, and the memory |
| `internal/maintainer` | the GitHub tools and their limits, and `components.yaml` with the versions it watches |
| `internal/server` | who may call over A2A, the protocol agents use to call each other |
| `internal/agent`, `internal/api`, `internal/secrets`, `internal/settings` | the parts both use |

## Test

```sh
just test          # format check, vet and every test that needs no Grafeo library
just test-memory   # the diagnostician's tests with its real memory
```

Both need Docker. The pre-commit hook `cluster-maintainer-go` runs the first set.
It does not compile `graph_grafeo.go`, so run `just test-memory` after a change to
the memory.

`just grafeo`, `just build` and `just test-board` build and test for riscv64.

## Settings

Environment variables. Files hold credentials, so that they can be replaced
while a program runs.

| Program | Required | Optional |
|---|---|---|
| both | `LISTEN_ADDR`, `PUBLIC_URL`, `CALLERS_FILE` (`name:token` lines), `MODEL_URL`, `MODEL`, `GATEWAY_TOKEN_FILE` | |
| diagnostician | `EMBEDDING_MODEL`, `MEMORY_DIR`, `OPENOBSERVE_URL` (ends in `/api/default`), `OPENOBSERVE_LOGIN_FILE` (`user:password`) | `NOMAD_URL`, `NOMAD_TOKEN_FILE` |
| maintainer | `GITHUB_REPO`, `GITHUB_TOKEN_FILE` | `DRY_RUN` (files nothing) |

`maintainer check` does one check for updates and exits. It needs neither
`LISTEN_ADDR`, `PUBLIC_URL` nor `CALLERS_FILE`.

## Know before you change it

- The OpenObserve login must not read traces. They hold the raw prompts of every
  gateway caller.
- What the diagnostician tells Hermes can still be published by Hermes, which has
  a GitHub token of its own.
- The maintainer's conversations end when it stops.
- A new part both programs import must not bring in either agent's package.
  `programs_test.go` checks the imports.
