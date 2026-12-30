---
type: component
title: Hermes, the agent gateway
description: "How the hermes job is assembled across both Terraform roots: four tasks on radxa, a refresher that keeps an hourly GitHub App token in a file, a loopback sidecar that keeps a rotating OpenViking token out of Hermes's environment, agentgateway for every model call, and a Vault OIDC client for Hermes Desktop. Lists the cross-root literals and the traps that shaped it."
tags: [hermes, agent, openviking, agentgateway, vault, oidc, nomad]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: hermes-jobspec
    resource: deployments/applications/services/hermes.hcl
  - id: hermes-jobspec-config
    resource: deployments/applications/services/hermes/config.yaml
  - id: ov-auth-proxy
    resource: deployments/applications/services/hermes/ov_auth_proxy.py
  - id: ask-diagnostician
    resource: deployments/applications/services/hermes/ask_diagnostician.py
  - id: ask-maintainer
    resource: deployments/applications/services/hermes/ask_maintainer.py
  - id: github-token-refresher
    resource: deployments/applications/services/hermes/github_token_refresher.py
  - id: github-app-create
    resource: scripts/github_app_create.py
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: hermes-dockerfile
    resource: applications/hermes/Dockerfile
  - id: openviking-tools
    resource: applications/hermes/openviking_tools/__init__.py
  - id: hermes-soul
    resource: deployments/applications/services/hermes/SOUL.md
  - id: save-to-openviking-skill
    resource: deployments/applications/services/hermes/skills/productivity/save-to-openviking/SKILL.md
  - id: runtime-jobspec
    resource: deployments/applications/services/hermes-runtime.hcl
  - id: runtime-image
    resource: applications/hermes-runtime
  - id: runtime-node
    resource: bootstrap/roles/gvisor_runtime
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: infra-variables
    resource: deployments/infrastructure/variables.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
---

# Hermes, the agent gateway

Hermes is two Nomad jobs pinned to radxa-dragon-q6a (192.168.2.50). `hermes`
is the gateway and holds every token. `hermes-runtime` runs what the model
writes and holds none ([below](#the-runtime)).
`hermes` runs the agent behind Telegram, email and an OpenAI-compatible API
on 8642, plus the dashboard Hermes Desktop signs into on 9119. Its memory is
OpenViking and every model call goes through
[agentgateway](/components/agentgateway.md).

## The pieces

**The jobspec**, `deployments/applications/services/hermes.hcl`, has one
group with four tasks. Its `config.yaml` and the provider's `plugin.yaml` are
files in `deployments/applications/services/hermes/`. All four share host networking, so `127.0.0.1` means
radxa itself.

| Task | Lifecycle | What it does |
|---|---|---|
| `config` | prestart, runs once | Copies `.env`, `config.yaml` and `SOUL.md` onto the `hermes_data` volume, rebuilds `/opt/data/skills-library` from a base64 bundle, fetches `JasperHG90/skills` as a tarball, and syncs the model-provider plugin |
| `ov-auth-proxy` | prestart sidecar | Listens on port 1934, for Hermes over loopback and for the runtime's bridge through ufw, and forwards to OpenViking on 1933 with a fresh bearer token from `secrets/ov_token` |
| `llm-token-proxy` | prestart sidecar | Listens on 127.0.0.1:8093 and forwards model calls to agentgateway with a Vault token Nomad refreshes in a file |
| `hermes` | main | Runs `start-hermes.sh`, which prunes clashing bundled skills and then `exec hermes gateway run`. s6 supervises the dashboard beside the gateway because `HERMES_DASHBOARD=1` |

The model-provider plugin is named `agentgateway`, with its old name `bifrost` as
an alias for sessions saved under it. It sends each main-loop call's session id as
the header `x-session-id`, so one chat
shows as one session under the hermes agent in OpenObserve ([OpenObserve](/components/openobserve.md#agents-and-sessions)).

**The image** is `ghcr.io/jasperhg90/hermes:<hermes_version>`, built from
`applications/hermes/Dockerfile`: the
`nousresearch/hermes-agent:v0.23.4` base plus `jq`, faster-whisper for voice
notes (installed with the base's own uv 0.13.5), the OpenViking memory-provider plugin and the
`openviking_tools` wrapper around it. The tag (`0.23.4-3`) is set once, in `nomad_job.hermes` in
`deployments/applications/services.tf`, and `just rebuild` in
`applications/hermes/justfile` reads it from there. Build and push
before applying a tag change. `force_pull = true` re-pulls on every alloc.

**The applications root** holds the job, its inputs and its secrets:

- `nomad_job.hermes` in `services.tf` feeds `SOUL.md`,
  `ov_auth_proxy.py`, `github_token_refresher.py` and every `skills/**/SKILL.md` into the template.
- `vault_kv_secret_v2.hermes_api_server` in `secrets.tf`, and the models Hermes
  may use, in `agentgateway_callers` (`variables.tf`).
- Three KV paths seeded by hand, not by Terraform:
  `secret/default/hermes/{telegram,email,nomad}`.
- `random_id.hermes_a2a` and the two secrets that carry it, one for each job
  that needs it.
- `local.firewall_rules.hermes` in `services.tf`: 8642 and 9119 from HAProxy
  (.30).

**The infrastructure root** holds its identity and its edge:

- `nomad_dynamic_host_volume.hermes_data` in `services.tf`, constrained to
  radxa.
- The `hermes` entry of `var.vault_openviking_workloads` (`variables.tf`),
  which drives three resources: `vault_identity_oidc_role.openviking_workload`
  (`oidc.tf`, published as `identity/oidc/token/openviking-hermes`), and
  `vault_policy.openviking_workload` plus `vault_jwt_auth_backend_role.openviking_workload`
  (`machine_roles.tf`). The JWT role is named `hermes`, which is what
  `vault { role = "hermes" }` in its other three tasks selects. `llm-token-proxy` logs in as
  `agentgateway-hermes`.
- `vault_identity_oidc_key.hermes_dashboard`,
  `vault_identity_oidc_client.hermes_dashboard` and its key registration in
  `oidc.tf`, plus the client's entry in `local.oidc_provider_client_ids`.
- `backend hermesgw` in `services/haproxy.hcl`, routing
  `hermes-gateway.lab.orangecluster.nl` to 192.168.2.50:9119.

## The runtime

`hermes-runtime` (`deployments/applications/services/hermes-runtime.hcl`) is an
sshd in gVisor. Hermes's `terminal.backend: ssh` sends it every shell command,
file tool call and `execute_code` script
([ADR 0066](/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md),
measured in [the prototype](/prototypes/hermes-shell-in-a-gvisor-sandbox-over-ssh/README.md)).

- **Memory.** 896 MB reserved, 3072 MB cap. The cap works because
  `nomad_scheduler_config.cluster` turns memory oversubscription on. 1024 MB
  reserved does not fit on radxa beside Hermes's 1536.
- **Node setup.** `bootstrap/roles/gvisor_runtime` installs gVisor from a dated
  release channel, adds a second root Podman socket whose default runtime is
  `runsc`, and loads the `sandbox_egress` nftables table. The socket's service
  requires that table, because without it the sandbox reaches the whole LAN.
- **Network.** Out to the internet and to `192.168.2.50:1934`. In from radxa
  only: a published port skips ufw, so the same table drops other callers of
  2222. `start.sh` relays `127.0.0.1:1934` inside the sandbox to that proxy, so
  scripts keep the address they always used.
- **Files.** `/opt/data` is the `hermes_runtime_data` volume. `newspaper`,
  `state` and `tmp` were copied there from `hermes_data` on 2026-12-17, and the
  two copies drift from then on. Cron `script` jobs still run in Hermes and read
  `hermes_data`.
- **Skills** are synced to `~/.hermes/skills`, with `/opt/data/skills` linked to
  it. `sync_back_max_bytes: 0` stops the sandbox from editing Hermes's copy.
- **Browser.** `browse URL` with `--links`, `--html` or `--screenshot FILE`.
  Hermes's `browser_exec` is off, since it runs the model's Python in Hermes.
- **Saving files.** The `openviking_tools` wrapper fetches a path from the
  runtime and refuses one that is not there. Upstream would read Hermes's own
  disk, `/secrets` included.
- **Task folders.** Nomad mounts `/local`, `/secrets` and `/alloc`
  world-writable. `start.sh` closes them, or the model could swap a mounted file
  for a symlink and have the next restart mount a host path.

Going back to a Hermes of 2048 MB needs the runtime stopped first:
`docs/how-to/put-hermess-shell-back-inside-hermes.md`.

## Other agents

Hermes's A2A server takes tasks from other agents on 127.0.0.1:9900. Only
agentgateway dials it
([how the route works](/components/agentgateway.md#hermes-over-a2a)). Any process
on radxa's host network can reach the port too, but needs one of the tokens in
`A2A_PEER_TOKENS`. The runtime has its own network and cannot.

- **A caller gets the operator's memory and tools.** Tasks run in the main
  profile, with the Telegram tools (`platform_toolsets.a2a`). Hermes tells its
  model that the message comes from another agent and is untrusted, and it hides
  email addresses in replies. The first is advice to a model, so before an agent
  someone else runs gets a grant, move A2A to a profile of its own.
- **A conversation takes five messages.** Hermes refuses the sixth as a possible
  loop between agents. `A2A_MAX_PINGPONG_TURNS` raises that, to 20 at most.
- **To turn it off, set `gateway.platforms.a2a.enabled` to `false`.** Deleting
  the entry does not, because `A2A_PORT` alone starts the server.
- **Without `A2A_PEER_TOKENS` there is no login.** Hermes then serves any process
  on radxa's host network. `hermes_a2a_callers` refuses an empty list for that
  reason.
- **A task sent while Hermes starts is lost.** It comes back completed and empty.
  The operator accepted that on 2026-12-17.

Hermes asks two other agents itself, both of the cluster maintainer: the
diagnostician with the tool `ask_diagnostician` ([ADR
0069](/decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md)),
and the orchestrator with `ask_maintainer` ([ADR
0076](/decisions/0076-every-agent-may-ask-the-orchestrator-and-only-the-operator-s-words-reach-its-model.md)).
Each is a plugin of our own in `deployments/applications/services/hermes/`, and
calls one address through `llm-token-proxy`. `ask_maintainer` sends fixed words
only.

- **Upstream's `a2a` toolset is off** in `agent.disabled_toolsets`. Its tools call
  any address the model names, radxa's loopback included, from the process that
  holds Hermes's tokens. Leaving it out of `platform_toolsets` is not enough: a
  cron job names its own toolsets, and Hermes's A2A server makes them available.
  Its client also follows the address on an agent's card past the sidecar, and
  gets a 401 (spike:hermes-asks-diagnostician/1).
- **The runtime cannot ask.** It has no way to the gateway, so a `curl` in
  Hermes's shell fails while the tool works.
- **Every platform has both tools**, cron and other agents' tasks included.
  Hermes turns a plugin's tools on everywhere
  (spike:hermes-asks-diagnostician/2).
- **Hermes stops a tool after 420 seconds by default.** A diagnosis may take
  longer, so `timeouts.tools` in `config.yaml` is 600.

The cluster maintainer reports its work to Hermes's webhook, on 127.0.0.1:8644
([ADR 0075](/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md)).
Hermes sends the text to the operator's Telegram and adds it to that chat's
history. No model runs (spike:maintainer-reports-to-hermes/1).

The diagnostician reports on alerts to a second route, `cluster-diagnostician`
([ADR 0077](/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md)).
A model wrote that text, so this route has no `mirror_to_session`: Hermes stores a
mirrored text as a message of the operator.

- **Each route needs its own secret.** With the first one's, the diagnostician
  could sign for the route that does mirror. `config.yaml` names it as
  `$$${env:DIAGNOSIS_WEBHOOK_SECRET}`: Terraform and Nomad each take one dollar off.
- **A missing secret fails quietly.** When the variable is unset, Hermes takes the
  reference itself as the secret, and that text is in git. When it is empty, the
  webhook does not start, and the maintainer's reports stop too
  (spike:alerts-trigger-diagnosis/1). So `start-hermes.sh` refuses to start Hermes
  without a value.
- **Links in a report can be clicked.** Hermes turns Markdown into Telegram's own
  format, so the diagnostician takes links out.
- **A failed delivery burns its id.** Hermes remembers a request's `webhook-id` for
  an hour, also when Telegram refused the text, and answers a repeat with 200 and
  `duplicate`. A sender needs a new id after a refusal.
- **A wrong signature gives 404**, the same as an unknown route.

## Apply order and the links between roots

Apply the infrastructure root first. `data.vault_identity_oidc_client_creds.hermes_dashboard`
in the applications root fails until the client exists, and the tasks cannot
log in until the `hermes` JWT role does. Inside the applications root,
`nomad_job.hermes` waits for `nomad_job.agentgateway` and
`nomad_job.hermes_runtime` to be healthy.

Nothing but matching literals links the two roots. Three must agree:

- `openviking_account = "lab"` in `nomad_job.hermes` and `account` in
  `var.vault_openviking_workloads.hermes`. Change one and the job writes as
  one account while it believes it is another.
- `hermes_dashboard_public_url` in `services.tf` and
  `local.hermes_dashboard_redirect_url` in `oidc.tf`, minus `/auth/callback`.
  Vault refuses a callback it does not hold.
- The HAProxy node address in `dashboard.trusted_proxies` in the jobspec's
  `config.yaml`. The dashboard sets its cookies `Secure` from
  `X-Forwarded-Proto`, and only trusts that header from a listed proxy.

## Traps, and what measured them

**A rotating token cannot live in Hermes's environment.** Vault identity
tokens carry no lease, so consul-template re-reads one about every five
minutes and each read mints a different JWT. Rendered into env with a restart
on change, Hermes restarted on every poll. That was measured
(`88b089f`), and it is why `ov-auth-proxy` exists: Hermes holds the constant
endpoint `http://127.0.0.1:1934`, the sidecar reads the token file on every
request, and the template uses `change_mode = "noop"`. Hermes still demands an
API key, so `OPENVIKING_API_KEY` is a placeholder. The sidecar drops any
`Authorization` or `X-API-Key` Hermes sends and adds its own.

**Hermes writes to OpenViking account `lab`, not `jasper`.** OV2 created
per-person accounts and migrated nothing, so `lab` held 2920 objects and
`jasper` a few dozen. Pointing Hermes at `jasper` gave it an empty memory
(`oidc.tf`, comment on `openviking_workload`). The OpenViking side is
[The OpenViking database](/components/openviking-database.md) and
`docs/explanation/openviking-identity.md`.

**Hermes's GitHub token is an hourly GitHub App token, in a file.** The
operator's App, installed on their personal account only, can write
contents, pull requests, actions and issues, and cannot create repositories
or edit workflows. Vault mints its tokens through
vault-plugin-secrets-github, at `github/token/hermes`. Only the
`github-token-refresher` task can read that path: its Vault role
`hermes-github` (infrastructure `machine_roles.tf`) binds on the task name.
The refresher writes the token to `/alloc/data/github-token` and mints a
new one once under 20 minutes are left. A Nomad template cannot keep it:
the token's lease cannot be renewed and consul-template re-reads it so late
that hermes could hold 3 minutes. git reads the file through a credential
helper in `/etc/gitconfig`. The `github` MCP server starts through
`sh -c` with the file's token and is respawned every 15 minutes. The token
must stay out of `/opt/data/.env`, because the gateway reloads that file
over the process environment on every turn. `scripts/github_app_create.py`
creates the App and writes its key straight to Vault's `github/config`.

**Hermes reads credentials from two channels.** The `config` task writes
`/opt/data/.env`. The `hermes` task gets a separate `secrets/file.env` with
`env = true`, plus an `env {}` block. The sets differ: `API_SERVER_KEY` exists
only in the process environment. Add a credential to both or
check which one the consuming code reads.

**Config lines that look load-bearing and are not.** `plugins.enabled` does
not select the memory provider, because the plugin scanner skips
`plugins/memory`; `memory.provider` does. Since v0.22.0 the
provider is no longer in the base image. The Dockerfile copies Volcengine's
catalog plugin 2.1.1, pinned by commit, into
`/opt/hermes/plugins/memory/openviking`, so no start fetches it from GitHub
([ADR 0019](/decisions/0019-hermes-openviking-plugin-built-into-the-image.md)).

**OpenViking is reached through tools only.** `memory.provider:
"openviking_tools"` selects a wrapper in
`applications/hermes/openviking_tools/`, which the
Dockerfile copies to `/opt/hermes/plugins/memory/openviking_tools` beside the
upstream plugin. It subclasses the upstream provider, imported as
`plugins.memory.openviking`, keeps its six `viking_*` tools and adds a
seventh, `viking_write` (below). It starts
upstream's `initialize` in the writes-off mode upstream uses for cron, subagent
and flush contexts, which stops turn uploads, session commits and memory
mirroring. It also skips the startup recovery of leftover sessions, which
upstream runs whatever that mode says, and returns no recall from `prefetch`.
Its module must define `register(ctx)`: without it, Hermes scans the module
for a provider class and builds the imported upstream one instead. `SOUL.md`
no longer tells the model to search at conversation start or save after each
reply. `cli/tests/test_hermes_openviking_tools.py` holds the wrapper's
behavior against a stand-in for upstream
([ADR 0020](/decisions/0020-agents-use-openviking-through-tools-only.md)).

**Saves go through a skill and a map.** The `save-to-openviking` skill
(`skills/productivity/save-to-openviking/SKILL.md`) files a link, file, note
or voice transcript under `viking://user/jasper/resources/`. It picks the
folder from `viking://user/jasper/resources/.map.md`, a map of top-level
folders that the skill seeds on its first save and appends to when the
operator picks a new one, and asks when the operator named no place. One line
in `SOUL.md` sends any save to the skill. With it, 8 of 8 test sessions loaded
the skill before doing anything else (spike:ov-save-skill/9). The map is written with `viking_write`,
which posts `content/write` through the plugin's client, because no upstream
tool writes an exact file
([ADR 0023](/decisions/0023-hermes-saves-from-a-skill-owned-map-of-roots.md)).
After a save the model tends to check the result with curl, so the skill says
to trust the returned `root_uri` (spike:ov-save-skill/9).

**A save into a new folder needs `create_parent`.** OpenViking 0.4.17.1
refuses a resource save whose `parent` folder does not exist, with a bare
404, unless the request sets `create_parent: true`. Plugin 2.1.1 builds the
payload from a fixed key list and never sends it, so the wrapper adds the
flag on the client for every save that names a parent
(spike:ov-save-skill/11).

**Voice notes are transcribed in the image.** The Dockerfile installs
faster-whisper 1.2.1 against the base's `uv.lock`, and `config.yaml` sets
`stt.provider: local` with the `base` model, which downloads to
`/opt/data/.cache` on the first voice note. The first transcription peaked at
593 MB, so with the gateway's ~800 MB the worst case is about 1.34 GB of the
1536 MB cap (spike:ov-save-skill/10). An unpinned install pulls PyAV 19.0.1
and breaks every transcription (spike:ov-save-skill/8).

**Sessions are kept.** v0.22 pruned ended sessions idle for 90 days at
startup by default. v0.23 turned that default off again; `config.yaml` still
sets `sessions.auto_prune: false` so the choice does not depend on it.

**Browsing goes through the runtime's `browse`.** v0.23.0 removed agent-browser
and the ten `browser_*` tools, and its `browser_exec` stays off here (see
[the runtime](#the-runtime)).

**Cron jobs follow the main model.** Under 0.21 every job pinned the main
model of the day it was created (`ollama/deepseek-v4-flash:0731`). When
Bifrost 2.3.1 began rejecting names its Ollama catalog no longer lists, every
pinned job failed with a 403 at its next run. On 2026-10-20 all twelve were
released with `hermes cron edit <id> --unpin`, so they follow
`model.default` in `config.yaml` at fire time and a model change needs no job
edits. A job pinned again with `--model` or `--pin` brings the trap back.

**Bundled skills shadow ours.** The base entrypoint's `skills_sync.py` copies
bundled skills into `/opt/data/skills/`. Some share names with the IaC
library, and Hermes refuses ambiguous names, which silently broke cron jobs.
`start-hermes.sh` deletes the clashing copies after the entrypoint has run.

**The skills bundle is one template on purpose.** Each line is
`<base64 path>|<base64 body>`, generated by a `%{for}` loop inside a heredoc.
A top-level `for` directive emitting blocks is valid Terraform but not valid
HCL to `nomad fmt` (`4aeb2b4`).

**External skills are unpinned.** `external_skills_jasperhg90_ref = "main"`,
and a failed fetch is logged and ignored. The deploy succeeds with those
skills missing.

**The image must run as root.** s6-overlay's `/init` remaps UIDs and chowns
the volume, then drops to the `hermes` user, which needs `CAP_SETGID`. radxa's
podman driver is rootful, so this works. Do not set a non-root `user` on the
`hermes` task.

**The dashboard is admin-grade.** Hermes runs with `HERMES_YOLO_MODE=true`,
`approvals.mode: "off"`, a Nomad token and a GitHub App token, so the dashboard
client is assigned to `operators` (developer and admin). Its ID token is the
bearer credential for seven days, with no refresh token and no revocation on
logout. Ending every session means replacing the client
(`terraform apply -replace=vault_identity_oidc_client.hermes_dashboard`), then
applying the applications root. `docs/explanation/vault-oidc-tokens.md` has
the general rules.

**Model names carry their provider's prefix.** agentgateway refuses a name
outside Hermes's entry in `agentgateway_callers` with a 403.

**Cron is registered by hand.** `applications/hermes/register-cron.sh` posts
`/cron add` commands to the chat API. The jobs persist on the volume, so run
it once, and again only when a schedule changes.

## History

Hermes reached its first memory server with a Nomad workload identity JWT in
R5 (`14e56ff`), then moved its memory to OpenViking (`8d6d115`), first with a
copied API key and then with its own Vault identity token (`0007e46`,
`88b089f`). U5 bumped the base image to `v2026.7.30` and Bifrost to 1.6.7.
`fe10862` moved to `v2026.8.31` (hermes-agent 0.21.0). `fd5134d` added the
dashboard and its OIDC client. `hermes-update` moved to hermes-agent v0.22.2
on 2026-10-20, with the OpenViking plugin built into the image.
`ov-no-auto-capture` (also 2026-10-20) turned off automatic recall and
capture, leaving the tools. `ov-save-skill` (also 2026-10-20) added the save
skill, `viking_write` and local voice transcription in `0.22.2-3`.
`hermes-file-toolset` (2026-11-27) renamed the platforms' `files` toolset to
`file`, which had left Telegram and email without file tools.
`hermes-update-0-23` moved to hermes-agent v0.23.4 in `0.23.4-1`: uv 0.13.5,
no system chromium, and skills on `browser_exec`. The operator chose to apply
it without copying `state.db` first. v0.23.3 moved `state.db` from schema 31
to 33, so there is no restore point for a rollback to `0.22.2-3`.

## Related concepts

- [agentgateway, the LLM gateway](/components/agentgateway.md)
- [The OpenViking service](/components/openviking-service.md)
- [Vault's OIDC provider and its clients](/components/vault-oidc-provider.md)
- [The workload identity chain, as built](/components/workload-identity-chain.md)
- [The host firewall](/components/host-firewall.md)

## Planned, not built

Both items were tickets in the loop that `5b2ed1b` (2026-10-19) reset. Neither
is a ticket in the current loop, so their plans survive only at `48f52e2`.

- `hermes-veerle-profile` (was planning): Veerle as a second profile in the same
  instance under `gateway.multiplex_profiles`. It waits on three forks. The
  dashboard has no per-profile authorization. The OpenViking memory provider
  reads raw `os.environ`, so it ignores per-profile scoping.
  `var.vault_openviking_workloads` cannot give one job two identity roles.
- `U6-evaluate-hermes-native-secrets` (was a stub): whether Hermes's own `secrets:`
  config should replace or join the Nomad template injection.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- commit `a055dcf`
- commit `fd5134d`
- commit `fe10862`
- loop ticket `U5-upgrade-hermes-bifrost-versions` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- `.loop/plans/hermes-veerle-profile.md` as of commit `3ec5d1e`, since deleted
- `.loop/plans/U6-evaluate-hermes-native-secrets.md` as of commit `48f52e2`, since deleted
