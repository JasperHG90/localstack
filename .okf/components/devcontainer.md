---
type: component
title: The devcontainer
description: "The devcontainer is the operator's workstation: an arm64 Ubuntu image with Docker-in-Docker for image builds, every variable in .devcontainer/.env injected into every process, and a PATH that puts the CLI's shims and pinned HashiCorp binaries ahead of the unpinned apt ones. A test holds the PATH order."
tags: [devcontainer, docker, tooling, path, tokens]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-10-19
sources:
  - id: dockerfile
    resource: .devcontainer/Dockerfile
  - id: devcontainer-json
    resource: .devcontainer/devcontainer.json
  - id: devcontainer-bootstrap
    resource: .devcontainer/bootstrap.sh
  - id: env-example
    resource: .devcontainer/.env.example
  - id: devcontainer-path-test
    resource: cli/tests/test_devcontainer_path.py
  - id: devcontainer-volumes-test
    resource: cli/tests/test_devcontainer_volumes.py
  - id: s3-cutover-test
    resource: cli/tests/test_s3_cutover.py
  - id: vault-token-file
    resource: cli/src/localstack_cli/auth/vault_token_file.py
  - id: apps-justfile
    resource: deployments/applications/justfile
---

# The devcontainer

`.devcontainer/` builds the machine every `just` recipe, Terraform run and
Ansible playbook is run from. It matters to a maintainer for three reasons:
it decides which `nomad`, `vault` and `consul` binary runs, it injects
credentials into every process, and it is the only place images are built.

## The image

`Dockerfile` starts from `jhginn/devcontainer:ubuntu2404-pyuv312-latest-gcloud`
and adds:

- `nomad`, `vault` and `consul` from HashiCorp's apt repository, with no
  version pin. These are not the binaries a shell runs (see PATH below).
- `prek`, `ansible-core`, `ansible` and `ansible-lint` as uv tools. prek runs
  the hooks in `.pre-commit-config.yaml`, and `just setup` installs its git
  hook with `--overwrite` so a hook left by pre-commit does not survive as
  `pre-commit.legacy` and fail every commit.
- `loopctl`, pinned to a commit of loop-engineering-harness. `just setup`
  moves prek's hook to `pre-commit.local` and runs `loopctl init`, so
  loopctl's commit gate owns `pre-commit` and runs prek's hook after it. The
  gate refuses every commit when loopctl is not on PATH, and `bootstrap.sh`
  runs `just setup` under `set -e`, so a broken loopctl install stops
  container creation.
- `migrate` and `mc` as arm64 binaries. `mc` comes from GitHub releases,
  because `dl.min.io` answers 410. `cli/src/localstack_cli/platforms.py`
  states the container is `linux_arm64`.
- A set of agent tools that nothing in the repo's gates depends on: Claude
  Code, openviking, ovx, `ov-sync` (pinned to `ov-sync-v0.3.0`, which several
  `docs/how-to/` pages use), rtk, codegraph and clx.

HashiCorp rotated its apt signing key, and the base image ships the old one,
so the first `apt-get update` failed with `NO_PUBKEY`. The Dockerfile fetches
the key with `ADD` before updating. The comment explains why `ADD`: BuildKit
keys the layer on the fetched content, so the next rotation rebuilds it, and a
failed fetch fails the build instead of writing an empty keyring.

## PATH, and which binary runs

The last line of the Dockerfile sets:

```
PATH="$HOME/.localstack/shims:$HOME/.localstack/bin:$HOME/.local/bin:$PATH"
```

`bootstrap.sh`, the `postCreateCommand`, runs `just install_cli` and then
`localstack deps --install --with-shims`. That fills `~/.localstack/bin` with
the HashiCorp CLIs at the versions in `bootstrap/inventory/group_vars/all.yml`
and writes shims into `~/.localstack/shims`. A bare `nomad` therefore runs the
shim, which runs the pinned binary with the session's token. The apt binaries
are reached only if `deps` failed, and `bootstrap.sh` prints a warning rather
than failing container creation in that case.

`cli/tests/test_devcontainer_path.py` asserts the order: shims before
binaries, both before the system `PATH`, and that `bootstrap.sh` asks for
the shims. It also asserts that no file in
`.devcontainer/` names `CONSUL_HTTP_TOKEN_FILE`, because that variable
outranks the token the shim exports and nothing writes the file.
[The localstack CLI](/components/localstack-cli.md) has the shim rules.

## Credentials in the environment

`devcontainer.json` passes `--env-file .devcontainer/.env` in `runArgs`, so
every variable in that gitignored file is in every process in the container.
`.devcontainer/.env.example` is the tracked list of keys:

- Cluster addresses (`VAULT_ADDR`, `NOMAD_ADDR`, `CONSUL_HTTP_ADDR`). The CLI
  reads these and nothing else for addresses
  (`cli/src/localstack_cli/config.py`).
- The three Vault unseal keys. Since 2026-11-28 it lists no Vault, Nomad
  or Consul token: `localstack login` brokers those.
- Day-0 bootstrap secrets (`TAILSCALE_AUTH_KEY`, `GITHUB_USER`,
  `GITHUB_PAT`), which the Ansible playbooks read with `lookup('env', ...)`
  ([Ansible bootstrap](/components/bootstrap.md)).
- SeaweedFS (`AWS_*`), Postgres and registry credentials for the operator's
  own tools.

The tokens were the trap. When `VAULT_TOKEN` is set, the stock `vault`
ignores `~/.vault-token`. The shim covers a bare `vault`, but anything that
bypasses it (a failed `deps`, a script that calls the binary by path, a
library reading the variable) acts with the token in the environment.
`vault_token_file.py` and the `warn_if_environment_shadows` check in
`cli/src/localstack_cli/commands/_common.py` exist to say so. Since
`docs-refresh` (2026-11-28) `.env.example` sets no `VAULT_TOKEN`,
`NOMAD_TOKEN` or `CONSUL_HTTP_TOKEN`, matching the operator's own `.env`, so
the `localstack login` session is what runs. The warnings stay for a copy of
`.env` that still sets one.

`bootstrap.sh` also sets an `mc` alias named `s3` from
`AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Since
`seaweedfs-cutover` (2026-10-20) `.env.example` lists all three, pointing at
`https://s3.lab.orangecluster.nl` (SeaweedFS) with the admin key from
`vault kv get secret/default/seaweedfs/admin`. The alias was `minio` before.
`bootstrap.sh` prints a warning and carries on when the variables are
missing. `cli/tests/test_s3_cutover.py` pins the alias and the example.

`deployments/applications/justfile` and the justfiles under `applications/`
that push to `ghcr.io` also load the same file with
`set dotenv-filename := "../../.devcontainer/.env"`. The app justfiles' image
recipes need `GITHUB_WRITE_PAT` and `GITHUB_USER` from it, a write-scoped
token that `.env.example` does not list.

## Docker-in-Docker

The `docker-in-docker` feature is there for the image recipes in each app's
own justfile: `rebuild-backend` and `rebuild-frontend` in
`applications/dash/justfile` and `applications/registry-ui/justfile`,
`rebuild` in `applications/hermes/justfile` and
`applications/hermes-runtime/justfile`, and `build`, `push` and
`release` in `applications/driftwatch/justfile` and
`applications/embark/justfile`, among others. Each runs
`docker build --pull --platform linux/arm64` and pushes to
`ghcr.io/jasperhg90/`. `hermes-runtime` is the exception: it runs on the MacBook, so it is
built for `linux/amd64`. The Hermes image is kept only for
[going back to radxa](/components/hermes.md#going-back-to-radxa). Each reads its image tag out of
`deployments/applications/services.tf`, so bump the tag there before
rebuilding. Hermes and driftwatch differ: neither image is deployed, and each
tag is in the app's own justfile.

## Mounts

`devcontainer.json` bind-mounts `~/.config/gcloud`, which the `google`
provider in the infrastructure root uses for the GCS backup bucket, `~/.ovx`,
and `~/.openviking` read-only. Creating the container fails when any of the
three is missing on the host.

Four named volumes hold state that outlives a rebuild:

- `loop-harness-uv-cache` at `/home/vscode/.cache/uv` and
  `loop-harness-prek-cache` at `/home/vscode/.cache/prek`. The names are the
  loop-engineering-harness devcontainer's, so both containers share one cache
  ([ADR 0013](/decisions/0013-devcontainer-shares-caches-with-loop-harness.md)).
  `UV_CACHE_DIR` and `PREK_HOME` in `devcontainer.json`'s `containerEnv`
  point at them, and
  `cli/tests/test_devcontainer_volumes.py` pins both names.
- `localstack-claude` at `/home/vscode/.claude`, with `CLAUDE_CONFIG_DIR`
  pointing there, so Claude Code's login, settings and plugins live in one
  volume of this repository's own.
- `localstack-cli-venv` at `cli/.venv`, which keeps the Linux venv apart from
  the macOS one the bind-mounted workspace would otherwise share.

A new named volume is owned by root when the image has nothing at its mount
point, which is the case for `cli/.venv`. `bootstrap.sh` chowns all four to
`vscode` before anything else runs.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `D2-cli-login-broker-tokens` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `D6-cli-deps-and-shims` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
