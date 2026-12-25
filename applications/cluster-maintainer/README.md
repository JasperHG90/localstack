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
| `cmd/` | the two programs, and `proxy`, their only way out |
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

## Test

```sh
just test          # format check, vet and every test that needs no Grafeo library
just test-memory   # the diagnostician's tests with its real memory
just test-sandbox  # builds the images and tries to break out of them
just test-filter   # the seccomp filter on arm64, amd64 and riscv64, emulated
```

All need Docker, and `test-sandbox` needs `python3` too. The pre-commit hook
`cluster-maintainer-go` runs the first set. It does not compile
`graph_grafeo.go`, so run `just test-memory` after a change to the memory, and
`just test-sandbox` after a change to the sandbox or an image.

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
| maintainer | `GITHUB_REPO`, `GITHUB_TOKEN_FILE` | `DRY_RUN` (files nothing) |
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
- The maintainer's conversations end when it stops.
- A new part both programs import must not bring in either agent's package.
  `programs_test.go` checks the imports.
