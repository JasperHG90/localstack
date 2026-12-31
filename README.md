<p align="center">
  <img src="assets/logos/localstack-logo.png" alt="localstack" width="440">
</p>

Infrastructure-as-code for a personal homelab cluster: an amd64 mini PC
(firebat) as the manager, plus Orange Pi, Raspberry Pi, Jetson Orin Nano and
Radxa boards as workers, and a MacBook for Hermes. One page per node is in
[`.okf/nodes/`](./.okf/nodes/index.md). Built on the HashiCorp stack (Nomad,
Vault, Consul) with Podman as the container runtime.

This is my lab, not a general-purpose template. Topology, hostnames, and service
choices are specific to my hardware. It's public as a reference, not as a
product.

## What it runs

- **Core:** Nomad, Vault, Consul
- **Edge:** HAProxy (TLS for `*.lab.orangecluster.nl`), oauth2-proxy in front
  of dash and registry-ui, an ACME job that renews the certificate, and Dex,
  which signs people in to OpenObserve through Vault
- **Data:** PostgreSQL, SeaweedFS (S3-compatible), Redis, NATS with
  JetStream, a private OCI registry, and a DuckLake catalog (a bucket and
  database roles, no job of its own)
- **Observability:** Prometheus, node-exporter, Alloy, otel-hostmetrics,
  otel-postgres and OpenObserve (dashboards, alerts, logs and traces), with
  OpenFGA for OpenObserve's role checks and openobserve-watcher checking
  OpenObserve from another node
- **AI and knowledge:** [Hermes](https://github.com/JasperHG90/hermes) (the
  agent), agentgateway (the LLM gateway), llm-guard (scores each prompt for the
  gateway), embark (embeddings and reranking on the Jetson's GPU), OpenViking (the context store) with ov-dash as its browser
  page, and ov-sync-consumer (syncs repository docs from SeaweedFS into
  OpenViking)
- **Pages:** dash (the cluster landing page) and registry-ui
- **Backups:** nightly GCS off-site jobs for PostgreSQL and SeaweedFS, and a
  restore job run on demand

## Layout

The repo is three deploy layers, plus a CLI and some supporting code:

| Layer | Path | What it does |
|---|---|---|
| Bootstrap | `bootstrap/` | Ansible playbooks: install Nomad, Vault, Consul, Podman and CNI on the nodes, seed initial secrets |
| Infrastructure | `deployments/infrastructure/` | Terraform: Vault mounts, identity, the OIDC provider and brokered machine roles, host volumes, PostgreSQL, SeaweedFS, the HAProxy edge, Prometheus, Alloy, otel-hostmetrics, NATS, Redis, oauth2-proxy, ACME and the backup jobs |
| Applications | `deployments/applications/` | Terraform: databases and roles, SeaweedFS buckets, Vault KV secrets, the registry, OpenObserve and the application jobs |
| CLI | `cli/` | Python: the `localstack` cockpit. `login`, `logout`, `whoami`, `env`, `token`, `config`, `breakglass`, `deps`, `monitor`, `status`, `service`, `secret` and `vault grants` |
| Application code | `applications/` | One folder per app with its source, tests, Dockerfile, README and justfile (such as dash and `ov-sync-consumer`), database migrations, and two small experiments. Jobspecs and the files Terraform reads stay in `deployments/` |
| Agent packages | `packages/` | APM packages for coding agents. `lab-agents` lets Claude Code and opencode [ask Hermes and the cluster maintainer](docs/how-to/ask-the-lab-agents-from-a-coding-agent.md) |
| CI | `.github/` | The `lab-auth`, `openviking-sync` and `agentgateway-agent` actions and the workflows that use them |
| Scripts | `scripts/` | Checks and one-off tools the recipes and hooks call |

Database schema changes live in `applications/migrations/` and run through [golang-migrate](https://github.com/golang-migrate/migrate).

User docs are in `docs/`, sorted into how-to guides, reference and explanation. Start at [docs/README.md](./docs/README.md). Decisions, lessons learned and unbuilt proposals for people working on this repo are in the [`.okf/`](./.okf/index.md) knowledge bundle.

## Conventions

- **Task runner:** [`just`](https://github.com/casey/just). Each major directory
  has its own `justfile`.
- **Container runtime:** Podman on the cluster nodes. Dev container uses Docker-in-Docker.
- **Secrets:** everything lives in Vault KV2. Nothing in this repo should
  contain a real credential. The handful of operator-local values
  (`prod.tfvars`, `.devcontainer/.env`) are gitignored and shipped as `.example`
  stubs.
- **Terraform state:** Consul backend.
- **Python:** 3.12 (see `.python-version`).

## Getting started

You will need: a cluster of Linux nodes with SSH access, and `just`,
Terraform and [uv](https://docs.astral.sh/uv/) locally.

```bash
# 1. Bootstrap cluster nodes (from a machine with SSH access)
cd bootstrap/
cp .env.example .env       # fill in initial secrets
just setup                 # install Ansible collections
just bootstrap             # SSH keys + playbooks

# 2. First infrastructure apply, on the bootstrap tokens. The userpass
#    login and the vault.lab edge do not exist yet, so run terraform
#    directly. VAULT_TOKEN is the root token in /opt/vault/init.json and
#    CONSUL_HTTP_TOKEN the token in /opt/consul/bootstrap_token, both on the
#    manager. NOMAD_TOKEN is the management token from Nomad's ACL bootstrap.
cd ../deployments/infrastructure/
cp vars/prod.tfvars.example vars/prod.tfvars   # fill in GCP project, etc.
export VAULT_ADDR=... VAULT_TOKEN=... NOMAD_TOKEN=... CONSUL_HTTP_TOKEN=...
terraform init -backend-config=./vars/backend-config.hcl
terraform apply -var-file=./vars/prod.tfvars

# 3. Install the CLI and log in. From here on every Terraform recipe runs
#    `eval "$(localstack env)"`, which needs this session.
uv tool install "git+https://github.com/JasperHG90/localstack@cli-v0.2.0#subdirectory=cli"
localstack login --vault-addr https://vault.lab.orangecluster.nl

# 4. Provision applications
cd ../applications/
cp vars/prod.tfvars.example vars/prod.tfvars   # fill in bot identity, etc.
just init && just apply
```

On a cluster that is already provisioned, skip step 2: log in (step 3) and
deploy each root as its README says:
[infrastructure](./deployments/infrastructure/README.md) first, then
[applications](./deployments/applications/README.md).

See [How to install the localstack CLI](./docs/how-to/install-the-localstack-cli.md)
for the details.

Pre-commit hooks run through [prek](https://github.com/j178/prek): JSON and
YAML checks, private-key detection, `nomad fmt`, `terraform fmt` and
`terraform validate`, ruff lint and format over `cli/`, `scripts/` and
`.github/actions/`, strict mypy over `cli/`, `scripts/` and
`.github/actions/openviking-sync`, the OpenViking config guard, `go vet`
and `go test` for `ov-sync-consumer`, `llm-guard` and `cluster-maintainer`,
`kmctl check` over `docs/` and `.okf/`, and the draw.io export that keeps each
`.drawio.png` in step with its diagram. No hook runs pytest. Run the tests with
`uv run --directory cli pytest`.

Run `just setup` from the repo root, then `just pre_commit` before
committing. `just setup` runs `loopctl init`, so it needs
[loopctl](https://github.com/JasperHG90/loop-engineering-harness) on your
PATH. The devcontainer has it.

## Local dev container

`.devcontainer/` builds a reproducible shell on the `jhginn/devcontainer`
base image. The base image brings Terraform, `just` and uv. The Dockerfile
adds Nomad, Vault, Consul, Ansible, prek, the `mc` S3 client, golang-migrate,
loopctl, Claude Code, and the OpenViking tools `openviking`, `ovx` and
`ov-sync`. Copy `.devcontainer/.env.example` to `.devcontainer/.env` and fill
it in before starting the container. It holds no Vault, Nomad or Consul
token: `localstack login` provides those.

The container bind-mounts three folders from your home directory, and
creating it fails if one is missing: `~/.config/gcloud`, `~/.ovx` and
`~/.openviking` (read-only). The uv and prek caches are the named volumes
`loop-harness-uv-cache` and `loop-harness-prek-cache`, shared with the
loop-engineering-harness devcontainer. Claude Code state and `cli/.venv` are
volumes of their own.

On create, `.devcontainer/bootstrap.sh` sets the `s3` mc alias, runs `just
setup`, and then runs `just install_cli` and `localstack deps --install
--with-shims`. `just install_cli` builds `cli/.venv`, which the workspace's
Python interpreter setting points at, and puts `localstack` on your PATH.
`deps` puts `vault`, `nomad` and `consul` at the versions the cluster runs
under `~/.localstack/bin`, and their PATH shims under `~/.localstack/shims`.
On a laptop the shims are opt-in. See
[docs/reference/cli-deps.md](./docs/reference/cli-deps.md).

`just setup` is not guarded, so if it fails (for example, loopctl is
broken), creating the container fails. The last two steps are guarded, so
neither failing stops the container from coming up. If they did fail, run
them by hand. Re-run `localstack deps --install` after a version moves in
`group_vars`. Creating the container is what triggers it, so a restart alone
will not fetch new binaries.

## Knowledge management with kmctl

Needs [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```
just bootstrap
```

That installs the kmctl CLI (`just kmctl`), installs the APM dependencies in
`apm.yml` (`just kmctl-install`), and creates `docs/` and `.okf/` when they
are missing (`just kmctl-init`). `just kmctl-check` confirms it worked.

`apm.yml` also carries the rest of the agent tooling: the skills, rules and
subagents in `.claude/`, each pinned to a commit. Only the `ask-agent` skill
comes from this repository, out of `packages/lab-agents`. APM cannot install two
things. The `slop-scan-for-docs` rule is a plain `.md` in a third-party repo,
so it is committed in `.claude/rules/`. The caveman plugin needs a marketplace,
so add it by hand:

```
claude plugin marketplace add juliusbrussee/caveman
claude plugin install caveman@caveman
```

Run `just` to see the other recipes. `AGENTS.md` says how this repository
keeps its knowledge.

## License

MIT. See [LICENSE](./LICENSE).
