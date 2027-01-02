---
type: component
title: Hermes, the agent gateway
description: "How Hermes runs natively on the MacBook: what the playbook builds, the tasks of its Nomad job, the ssh tunnel that brings agents and reports to it from radxa, the pf rules, and its runtime in gVisor. Lists the literals that must agree and the traps that shaped it."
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
  - id: ask-analyst
    resource: deployments/applications/services/hermes/ask_analyst.py
  - id: ask-diagnostician
    resource: deployments/applications/services/hermes/ask_diagnostician.py
  - id: ask-maintainer
    resource: deployments/applications/services/hermes/ask_maintainer.py
  - id: mac-tools
    resource: applications/mac-tools
  - id: mac-tools-guard
    resource: deployments/applications/services/hermes/mac_tools_guard.py
  - id: approval-no-fallback
    resource: deployments/applications/services/hermes/approval_no_fallback.py
  - id: github-triage
    resource: deployments/applications/services/hermes/github_triage.py
  - id: github-ship
    resource: deployments/applications/services/hermes/github_ship.py
  - id: ship-profile
    resource: deployments/applications/services/hermes/ship_profile.yaml
  - id: hermes-ship-runtime
    resource: deployments/applications/services/hermes-ship-runtime.hcl
  - id: hermes-forage
    resource: deployments/applications/services/hermes-forage.hcl
  - id: hermes-event-workflow
    resource: .github/workflows/hermes-event.yaml
  - id: triage-profile
    resource: deployments/applications/services/hermes/triage_profile.yaml
  - id: github-token-refresher
    resource: deployments/applications/services/hermes/github_token_refresher.py
  - id: github-app-create
    resource: scripts/github_app_create.py
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: hermes-install
    resource: bootstrap/roles/macos_hermes
  - id: hermes-tunnel
    resource: bootstrap/roles/hermes_tunnel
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

Hermes is two Nomad jobs on [the MacBook](/nodes/macbook.md) (192.168.2.32), in the
node pool `macbook`. `hermes` is the gateway and holds every token. `hermes-runtime` runs
what the model writes and holds none ([below](#the-runtime)). They moved there from radxa on
2026-12-30 ([ADR
0078](/decisions/0078-hermes-s-macbook-is-one-nomad-node-that-runs-native-jobs-and-gvisor-containers.md)).
`hermes` runs the agent behind Telegram, email and an OpenAI-compatible API
on 8642, plus the dashboard Hermes Desktop signs into on 9119. Its memory is
OpenViking and every model call goes through
[agentgateway](/components/agentgateway.md).

## The pieces

**The install** is `bootstrap/roles/macos_hermes`, run by `just macbook`. It builds Hermes
1.1.2 from source in `/opt/nomad/hermes/1.1.2`, with its two web interfaces, Node, the
OpenViking plugin and wrapper, and whisper.cpp. Every download has a pinned commit, checksum
or lock file. `macos_hermes_version` in the role and `hermes_version` in
`deployments/applications/services.tf` name that folder, and a test keeps them equal. A new
version gets a folder of its own. `security.allow_lazy_installs: false` keeps it that way: without
it, Hermes 1.1.2 installs the plugins its online catalog calls default, into an environment of
its own.

**The jobspec**, `deployments/applications/services/hermes.hcl`, runs every task with
`raw_exec`: a plain process of the Mac's user, with nothing between it and the Mac. Its
`config.yaml` and the provider's `plugin.yaml` are files in
`deployments/applications/services/hermes/`.

`start-hermes.sh` waits up to 45 seconds for port 8642 to be free before starting Hermes,
because on macOS a port stays reserved in TIME_WAIT for about 30 seconds after a connection
on it closes (`net.inet.tcp.msl` is 15000). The old gateway has exited, but Hermes binds
without `SO_REUSEADDR`, so its bind fails with errno 48 during that time. The check uses a
plain bind, like Hermes, so it sees the reservation. If the port is still held it exits
non-zero, so the group's `restart` policy (`mode = delay`, 10 attempts) retries the task
instead of leaving the API server parked.

| Task | Lifecycle | What it does |
|---|---|---|
| `config` | prestart, runs once | Copies `.env`, `config.yaml` and `SOUL.md` to `/opt/data`, rebuilds `/opt/data/skills-library` from a base64 bundle, fetches `JasperHG90/skills` as a tarball, and syncs the plugins, two of them [from Nous Research](#plugins-from-nous-research) |
| `ov-auth-proxy` | prestart sidecar | Listens on 127.0.0.1:1934, for Hermes and for the runtime, and forwards to OpenViking's edge name with a fresh bearer token from `secrets/ov_token` |
| `llm-token-proxy` | prestart sidecar | The same script on 127.0.0.1:8093, for model calls to agentgateway. agentgateway has no build for an Intel Mac |
| `github-token-refresher` | prestart sidecar | Keeps an hourly GitHub App token in a file |
| `git-push-proxy` | prestart sidecar | Listens on 127.0.0.1:1936 and sends the runtime's `git push` to GitHub with that token, to the operator's public repositories and the names in `hermes_push_branches` ([below](#the-runtime)) |
| `hermes` | main | Runs `start-hermes.sh`: waits for 8642 to be free, Hermes's config migration, `skills_sync.py`, a prune of clashing bundled skills, then `hermes gateway run` |
| `dashboard` | main | `hermes dashboard`. It runs the agent too, for Hermes Desktop, so it gets the same environment and reads the `hermes` task's key file |
| `tunnel` | main, a group of its own | An ssh tunnel to radxa ([below](#the-tunnel)) |

Tasks find their files through `NOMAD_TASK_DIR`, `NOMAD_SECRETS_DIR` and `NOMAD_ALLOC_DIR`,
because `raw_exec` has no `/local`, `/secrets` or `/alloc`. Hermes fills the last one
into the GitHub entry of `config.yaml` itself. Nomad writes the path in `terminal.ssh_key`,
because in a chat turn Hermes reads that section without filling anything in.

**The data** is the folder `/opt/data`, the path it had in the container, because sessions
and cron jobs have it stored.

The model-provider plugin is named `agentgateway`, with its old name `bifrost` as
an alias for sessions saved under it. It sends each main-loop call's session id as
the header `x-session-id`, so one chat
shows as one session under the hermes agent in OpenObserve ([OpenObserve](/components/openobserve.md#agents-and-sessions)).

**The applications root** holds the job, its inputs and its secrets:

- `nomad_job.hermes` in `services.tf` feeds `SOUL.md`,
  `ov_auth_proxy.py`, `github_token_refresher.py` and every `skills/**/SKILL.md` into the template.
- `vault_kv_secret_v2.hermes_api_server` in `secrets.tf`, and the models Hermes
  may use, in `agentgateway_callers` (`variables.tf`).
- Three KV paths seeded by hand, not by Terraform:
  `secret/default/hermes/{telegram,email,nomad}`.
- `random_id.hermes_a2a` and the two secrets that carry it, one for each job
  that needs it.

**The infrastructure root** holds its identity and its edge:

- `nomad_dynamic_host_volume.hermes_data` in `services.tf`, on radxa: Hermes's data from
  before the move ([going back](#going-back-to-radxa)).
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
  `hermes-gateway.lab.orangecluster.nl` to 192.168.2.32:9119.

**The firewall** is pf. `/opt/nomad/etc/hermes.pf` lets only HAProxy's node reach 8642
and 9119, over IPv4. A LaunchDaemon loads it at boot into an anchor below `com.apple/`,
which macOS's own `/etc/pf.conf` evaluates, so a macOS update that replaces that file
changes nothing here.

## Plugins from Nous Research

The `config` task also fetches `NousResearch/hermes-labs-plugins` at a pinned commit, checks the
archive's SHA-256, and copies two plugins from it. When that fails, the last copies stay and Hermes
starts. An install from Hermes Desktop would be off after the next deploy, which writes `config.yaml` from
git.

- **`inbox`** adds `/inbox`: failed jobs, stuck work and what runs next.
- **`market-desk`** adds the `market_*` tools for prices and SEC filings, on every platform. Its data tools
  need an environment that the operator builds once, because a failed build in the deploy would stop
  Hermes. `mac_tools_guard` refuses `market_add_file` to every session: it reads any document on
  the Mac (spike:hermes-market-plugins/3).
- **The pages are not part of the deploy.** Hermes Desktop reads them from its own computer
  (spike:hermes-market-plugins/1). This goes for the page of `market-desk` and all of `slop-sans`:
  [How to add plugin pages to Hermes Desktop](../../docs/how-to/add-plugin-pages-to-hermes-desktop.md).

To move to another commit, change it and the SHA-256 in `hermes.hcl`, and the commit and both
checksums in the how-to. A test compares the commits.

## Reading web pages

`web_extract` reads pages through forage, the job `hermes-forage` on the Mac: with plain HTTP, and
in a browser when a page needs one. `web_search` still goes round the free services of outside
companies, because forage was slow at it and often gave an inexact link (spike:hermes-forage/4).
Scripts in the sandbox of the chats, such as the blog scraper, reach forage on `127.0.0.1:3672`
([ADR 0095](/decisions/0095-scripts-in-hermes-s-sandbox-read-web-pages-through-forage.md)).

- **When forage is down**, answers too late or cannot read any page of a request, Hermes asks one of
  those free services. That company then gets the address. One failed page among others stays an
  error.
- **A script that wants the whole page** sends `"formats": ["html"]`, `"only_main_content": false` and
  `"engine": "trafilatura"` to `POST /extract`. Without the last one, a page that needs the browser
  comes back as its main text only, without an error: 0 links of 272 for one list of articles
  (spike:sandbox-reads-through-forage/1).
- **Forage shows its callers little of each other.** The job turns its list of requests and its cache
  off. Its browser is one for all and keeps cookies (spike:sandbox-reads-through-forage/3).
- **Page addresses are in its log**, which goes to OpenObserve like the log of every job.
- **The deploy changes the plugin.** It downloads `aldemaroc/forage` like the plugins above, and makes
  `is_available()` in `provider.py` return `False`. With `web.extract_backend` alone, Hermes also
  searches with forage, and no setting stops that (spike:hermes-forage/7). When upstream's code no
  longer matches, the deploy warns and keeps the last copy. `setup.sh` takes
  the setting out when there is no copy.
- **It reaches only the internet.** It fetches any address the model names, so it holds no token, and
  it has a Docker network with firewall rules of its own ([the node](/nodes/macbook.md)). It answers
  on the Mac's loopback, port 3672, without a key.
- **Size.** 4 GB of memory. One worker opens up to five browser pages, which took 2.9 GB at most
  (spike:hermes-forage/6). The image is 3.9 GB.
- **The profiles `triage` and `ship` do not have the plugin.**

To move to another release, change the image in `hermes-forage.hcl`, and the commit and the SHA-256
in `hermes.hcl`.

## The check of risky commands

Hermes marks a command that matches its list of risky patterns. In a chat, `ollama/clef:27b`, on
Ollama Cloud behind the lab's gateway, then judges it
([ADR 0092](/decisions/0092-a-decision-model-judges-hermes-s-risky-commands.md)). An approved command
runs. Hermes asks the operator in the chat about any other, also when the model cannot be reached,
and refuses it after five minutes without an answer.

- **`jev-approvals`** is the plugin that asks the model. The `config` task downloads
  `anpicasso/hermes-jev-approvals` like the plugins above. It is a model provider, so
  `plugins.enabled` does not name it.
- **Its key is in a place of its own.** `plugins.entries.jev-approvals.settings.key_env` names the
  variable. With a key in `auxiliary.approval`, Hermes skips the plugin. The plugin takes HTTPS only,
  so it does not use the `llm-token-proxy`. Terraform copies the gateway's virtual key
  `hermes-approvals` to `default/hermes/approvals`.
- **`approval_no_fallback`** is ours. Without it, Hermes lets its chat model judge the command when
  the decision model fails, and says nothing about it (spike:hermes-jev-approvals/4).

Not every command is judged:

| What | What happens |
|---|---|
| A command that matches no pattern | It runs |
| A command of a pattern that the operator answered with `Session` or `Always` | It runs |
| The `github`, `mac` and OpenViking tools | They run. `approvals.tools` still asks before a shortcut |
| A scheduled job, a webhook, an API call without a listener, and the turn that follows a background command or delegated work | A marked command runs (`cron_mode`, `unattended_mode`) |
| A `/loop` run in a chat | The model judges, as in a typed turn. What it does not approve is refused after five minutes without an answer |
| The profiles `triage` and `ship` | A marked command runs: their own files keep `approvals.mode: "off"` |
| Another agent's task over A2A | The model judges. What it does not approve is refused after up to five minutes |

**There is a way round the check.** A model that was refused can start a background command or make
a scheduled job, and the refused command then runs unchecked in the turn that follows. The sandbox
is the barrier, and this is a second look.

## Coming back to a chat by itself

The plugin `heartbeat2` is on trial. At a set time Hermes takes a turn in the same chat, and knows
what the chat was about. The `config` task downloads it at a pinned commit, like the plugins above.

- **What starts a turn.** `/pulse add in 1h ...` is a reminder of the operator. A wake that Hermes
  proposes waits for `/pulse ok`. `/pulse status` shows both, and `/pulse cancel` ends one.
- **Limits for Hermes's own wakes:** four turns and three messages a day in each chat. Messages wait
  from 22:00 to 08:00, Dutch time. The daily limits held in a test (spike:hermes-heartbeat-trial/1).
- **Watchers are off,** because the plugin runs them on the Mac, outside the sandbox.
- **Mail turns do not get its tool.** Turns from other agents see it, but the plugin
  refuses to set a wake there.

What the limits do not do:

- **A wake has the tools of its chat.** `mac_tools_guard` refuses it the Mac's apps and the old chats
  (spike:hermes-heartbeat-trial/2). It can read what is in its own chat, text of a mail included, and
  it has the web and the sandbox.
- **The daily limits do not stop the operator's own one-time reminders.** A one-time wake that Hermes
  marked as asked for counts as one of those after `/pulse ok`. Quiet hours do hold them: one set at
  noon for 23:00 comes at 08:00. A repeating reminder can be skipped when the day's limit is reached,
  and Hermes says so when the operator next writes.
- **Hermes can reword a reminder of the operator** without asking. It then counts as Hermes's own.
- **A wake can go round the check of risky commands.** The decision model judges its commands, but not
  those of the turn after a background command, as above.
- **The plugin's cap in dollars does nothing,** because Hermes knows no price for these models.

To remove it, revert its commit and deploy. Its data stays in `/opt/data/plugin-data/heartbeat2`.

## The tunnel

Hermes's A2A server (9900) and webhook (8644) listen on the Mac's loopback, and
agentgateway dials the same ports on radxa's. The task `tunnel` joins them with `ssh -R`,
so neither port is on the network and agentgateway did not change
(spike:hermes-on-macbook/5).

- **The key can do nothing else.** It logs in as `hermes-tunnel`, which has no shell, and
  may open those two listeners only (`bootstrap/roles/hermes_tunnel`). `just macbook`
  makes the key on the Mac, and it is nowhere else.
- **A cut connection is back within about a minute.** Both ends drop a dead one after 45
  seconds. Until radxa does, its two ports are taken and a new tunnel is refused, so the
  task tries again every 10 seconds. After ten tries in five minutes Nomad waits for the
  five minutes to end, so after a longer outage the tunnel can take that long to return.
- **It is a group of its own**, so Hermes keeps running while it is down. Agents and
  the maintainer's reports then get an error from agentgateway.

## The runtime

`hermes-runtime` (`deployments/applications/services/hermes-runtime.hcl`) is an
sshd in gVisor. Hermes's `terminal.backend: ssh` sends it every shell command,
file tool call and `execute_code` script
([ADR 0066](/decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md),
measured in [the prototype](/prototypes/hermes-shell-in-a-gvisor-sandbox-over-ssh/README.md)).

- **Where.** An amd64 container in the Mac's VM `sandbox`, whose Docker runs everything under
  gVisor ([the node](/nodes/macbook.md)).
- **Size.** It may use all 12 CPUs and 200 GB of the VM's disk, so that Hermes can build
  code. It gets 8 GB of memory, which is also the cap. The sandbox for builds reserves 3 GB and
  may use 6, and forage gets 4, so all three fit in the VM's 20 GB with 2 GB left for its kernel,
  Docker and gVisor. The
  higher cap works because `nomad_scheduler_config.cluster` turns memory oversubscription on.
- **Network.** Out to the internet and to three ports of `192.168.5.2`, the Mac: 1934 is
  Hermes's OpenViking proxy, 1936 its git push proxy and 3672 forage. In from the Mac only, on
  127.0.0.1:2222. `start.sh` relays `127.0.0.1:1934` and `127.0.0.1:3672` inside the sandbox to the
  first and the last, so scripts use the addresses that Hermes uses on the Mac.
- **Tools.** Python, Node, Go, Rust, CMake, a JDK, SQLite, ffmpeg, and LibreOffice with
  Python libraries for Word, Excel and PowerPoint files. A command may take 15 minutes.
- **One ssh connection for all chats.** Hermes closes it when any chat has been idle for five
  minutes, which ended the command of another chat. `bin/ssh`, first in Hermes's `PATH`, turns
  that `-O exit` into `-O stop`, so running commands finish.
- **git.** Clones go to GitHub without a login, so only public repositories work.
  `start.sh` sends pushes to `git-push-proxy`, which holds the token
  ([ADR 0091](/decisions/0091-a-terraform-list-says-what-hermes-s-sandboxes-may-push-to.md)).
  The list `hermes_push_branches` in `deployments/applications/variables.tf` says what both
  sandboxes may push to: by default `hermes/` branches, `loop-state` and `refs/loop-landed/`.
  The last two are what `loopctl state push` sends. A changed list works after the next apply.
- **Commits** have the GitHub App's bot account as author, which `start.sh` sets for git.
- **Keys.** The VM has none of the Mac's files, so the host key and Hermes's public key come
  as environment variables. `start.sh` writes them to files and drops the variables.
- **ssh settings.** Hermes passes ssh no file names, so the keepalive and the known host come
  from `/etc/ssh/ssh_config.d/hermes-runtime.conf`, which the role writes.
- **Files.** `/opt/data` is the Docker volume `hermes_runtime_data`, in the VM. Deleting the VM
  deletes it. `newspaper`,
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

## The loop

Hermes works tickets with the operator's loop harness, loopctl, in any repository it clones (ADR 0093).

- **The plugin** `loop-harness` is in Hermes itself. `just macbook` copies it to
  `/opt/nomad/hermes/loop-harness-4.4.1`, and the `config` task links it. When the files are missing that
  task fails, because Hermes would start without the gates and not say so.
- **loopctl** is in the image of the runtime, owned by root. The plugin runs five checks there before each
  command, which adds about 1.2 seconds (spike:hermes-runs-the-loop/2). When they do not answer, the command is
  refused.
- **The harness's repository is private.** So both come from the operator's machine: the playbook and
  `just rebuild` in `applications/hermes-runtime` fetch the commit that the role names, with the operator's
  GitHub login. For a new release, change the version and commit in the role, `loopctl_version` in
  `services.tf` and the devcontainer's pin, which a test compares. Then give the image a new tag, run `just rebuild`
  and `just macbook`, and apply.
- **Steps that are the operator's** are asked in Telegram, also with `approvals.mode: "off"`
  (spike:hermes-runs-the-loop/3). A question waits 15 minutes, and holds up the loop's tools for every other
  chat. Mail and other agents do not get these tools. Scheduled jobs and Hermes Desktop do, because they have no list in
  `platform_toolsets`. A question in a job counts as no.
- **Where the loop applies.** The skill `run-the-loop` has the procedure: use the state on the branch
  `loop-state`, and ask the operator before setting the loop up.
- **What Hermes cannot do any more.** In a clone that has `.loop/`, each commit needs a green stamp, in every
  chat and job. The runtime lacks the tools for this repository's gates, so Hermes cannot commit in a clone of
  it. The build of a GitHub issue still can: its profile does not have the plugin. `loop-harness` also refuses
  typed input to a background process, in every repository.
- **The checks are guardrails.** A model that means to can go round them. The boundary is the push proxy and
  the operator's merge.

## kmctl

Hermes has kmctl 1.5.0 for repositories with an `.okf/` folder: the command is in the image of the
runtime, its tools are an MCP server there, over ssh like loopctl's, and `just macbook` fetches
its plugin, which has the skills `kmctl:decision-gaps` and `kmctl:write-docs`.

- **The plugin's briefing stays silent here.** kmctl looks for `.okf/` on the Mac, and the clones are
  in the sandbox. So SOUL.md tells Hermes to run `kmctl briefing` in the clone.
- **Telegram, scheduled jobs and Hermes Desktop get the tools**, like loopctl's. Mail and other agents do
  not. They can load the two skills, but cannot finish them, because both need the tools.
- **A clone that pins another release** of kmctl, as this repository does, gets that one from the command.
  `kmctl briefing` is 1.5.0 until uv has the pinned one in its cache. The tools are always 1.5.0.
- **One commit in two places**: the role's sources and the image's Dockerfile. A test compares them.

## Going back to 0.23.4

Hermes 1.1.2 moved `state.db` from schema 33 to 35 at its first start, and nobody tried whether
0.23.4 opens that. So the data as it was before the switch is kept in
`/opt/nomad/hermes/data-0.23.4`. What happened since then is only in `/opt/data`.

1. Stop the job: `nomad job stop hermes`.
2. On the Mac, move `/opt/data` aside with `sudo mv /opt/data /opt/data-1.1.2`, and put the
   copy in its place with `sudo cp -Rcp /opt/nomad/hermes/data-0.23.4 /opt/data`. Both need
   sudo, because `/opt` is root's, and `-p` keeps the files the Mac user's.
3. Revert the commit of `hermes-update-1-1`, which sets `macos_hermes_version` and
   `hermes_version` to 0.23.4 again.
4. Run `just macbook`. The folder of 0.23.4 is still there, but all versions share one MacTools
   app, and this builds it again for the old one.
5. Apply `deployments/applications`.

Hermes 0.23.4 remembers a report's id also when Telegram refused the text. The senders keep
one id for all tries, so on 0.23.4 a report that Telegram refuses once is lost.

## Going back to radxa

Hermes's old data is still on radxa, as it was at the move. What happened since then is only
on the Mac.

1. Stop both jobs: `nomad job stop hermes`, then `nomad job stop hermes-runtime`. Two gateways
   must never read one Telegram bot.
2. Revert the commit of `hermes-on-macbook`, and apply both Terraform roots. This also
   puts back radxa's firewall rules, if someone deleted them. The images `hermes:0.23.4-3` and `hermes-runtime:0.1.2` are
   still in the registry.

That Hermes is 0.23.4 too, so it also loses a report that Telegram refuses once.

## Other agents

Hermes's A2A server takes tasks from other agents on 127.0.0.1:9900. Only
agentgateway dials it
([how the route works](/components/agentgateway.md#hermes-over-a2a)). Any process
on radxa or the Mac can reach the port too, but needs one of the tokens in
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
  on radxa or the Mac. `hermes_a2a_callers` refuses an empty list for that
  reason.
- **A task sent while Hermes starts is lost.** It comes back completed and empty.
  The operator accepted that on 2026-12-17.

Hermes asks three other agents itself, all of the cluster maintainer: the
diagnostician with the tool `ask_diagnostician` ([ADR
0069](/decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md)),
the orchestrator with `ask_maintainer` ([ADR
0076](/decisions/0076-every-agent-may-ask-the-orchestrator-and-only-the-operator-s-words-reach-its-model.md)),
and the analyst with `ask_analyst` ([ADR
0094](/decisions/0094-the-operator-asks-the-trace-analyst-through-hermes.md)).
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
- **Only the operator's own Telegram messages use `ask_analyst`.**
  `mac_tools_guard` refuses it to every other turn, because the AI traces hold
  what every agent was asked.
- **Every platform has the other two tools**, cron and other agents' tasks
  included. Hermes turns a plugin's tools on everywhere
  (spike:hermes-asks-diagnostician/2).
- **Hermes stops a tool after 420 seconds by default.** A diagnosis may take
  longer, so `timeouts.tools` in `config.yaml` is 960.

The cluster maintainer reports its work to Hermes's webhook, on 127.0.0.1:8644
([ADR 0075](/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md)).
Hermes sends the text to the operator's Telegram and adds it to that chat's
history. No model runs (spike:maintainer-reports-to-hermes/1).

The diagnostician reports on alerts to a second route, `cluster-diagnostician`
([ADR
0077](/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md)).
A model wrote that text, so this route has no `mirror_to_session`: Hermes stores
a mirrored text as a message of the operator. The analyst's daily report on the
AI traces, which is off, has a third route, `cluster-analyst`, for which the same holds
([ADR 0086](/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md)).

- **Each route needs its own secret.** With the first one's, the diagnostician
  could sign for the route that does mirror. `config.yaml` names it as
  `$$${env:DIAGNOSIS_WEBHOOK_SECRET}`, and the analyst's as
  `$$${env:TRACES_WEBHOOK_SECRET}`: Terraform and Nomad each take one dollar
  off.
- **A missing secret fails quietly.** When the variable is unset, Hermes takes the
  reference itself as the secret, and that text is in git. When it is empty, the
  webhook does not start, and the maintainer's reports stop too
  (spike:alerts-trigger-diagnosis/1). So `start-hermes.sh` refuses to start Hermes
  without a value.
- **Links in a report can be clicked.** Hermes turns Markdown into Telegram's own
  format, so the diagnostician takes links out.
- **One signed id serves all tries of a report.** Hermes answers a repeated id with
  200 and `duplicate` for an hour, also after a restart. It forgets the id when the
  delivery failed, so the next try is sent. It uses our `webhook-id` only with the
  Standard Webhooks signature (`webhook-signature`), which covers it. For
  `X-Webhook-Signature-V2` it makes an id from the timestamp and the body, so each try
  counts as a new report (spike:reports-arrive-once/1).
- **A report can still get lost.** If agentgateway gives up while Hermes is still
  sending, the next try gets `duplicate`, and nobody sends the text again when Telegram
  then refuses it. The same happens when Hermes stops during a send.
- **A report can still arrive twice** when Telegram took the text and its answer to Hermes
  got lost.
- **A wrong signature gives 404**, the same as an unknown route.

## GitHub issues

The label `Hermes` on an issue starts a triage
([ADR 0085](/decisions/0085-github-reaches-hermes-through-one-public-path.md)).
A workflow in the repository calls `.github/workflows/hermes-event.yaml`, which joins
the tailnet, signs GitHub's event and posts it to the webhook route `github-triage`
([ADR 0087](/decisions/0087-github-s-events-reach-hermes-through-lab-auth-and-one-shared-workflow.md)).
The route's filters take only that label from the operator. The prompt holds the
repository and the issue number. The model reads the rest itself, and hands in a
draft. The plugin `github_triage` does what must not depend on the model:

- **It limits every run that a webhook starts.** Such a run can read an issue, the
  issues and the files of the event's own repository, and hand in one draft. The
  plugin blocks all else, so a new tool is blocked until someone adds it.
- **It looks inside `tool_call`.** Hermes offers the tools of plugins and MCP
  servers only through that wrapper. A guard that blocks it blocks every triage,
  and one that passes it unread lets every tool through.
- **It refuses `..` in a file path.** The GitHub server pastes the path into the URL
  as it is, so `../../other/contents/x` would read another repository.
- **It sends the draft itself, without a parse mode.** Hermes's own send helper
  stores the text in the operator's chat as the operator's words, and Telegram's
  Markdown hides where a link leads.
- **It refuses text that does not show**, so the operator sees every character that
  GitHub gets.
- **It looks before it posts again.** GitHub can answer with an error after it took a
  comment. So a second approval first reads the issue's new comments.
- **It asks with buttons.** `Build it`, `Only post it` and `Drop it` are under the last
  message of the draft, and carry its id. Hermes gives the plugin taps on `triage:` buttons
  (`register_sdk_button`), and the plugin checks the person and the chat as it does for the
  command. The draft is in the store, so a button works after a restart.
- **It posts the kept text.** A tap or `/triage approve ID` runs code and no model. The
  drafts are in `github_triage.db` in Hermes's data folder.

The run has a Hermes profile of its own, `triage` (`triage_profile.yaml`), which
`gateway.profile_routes` picks for this route. In the main profile its prompt held
`MEMORY.md`, `USER.md` and `SOUL.md`, so a hostile issue could ask for them. The profile
has none of these, and its `.env` holds only the placeholder for the model key and Nomad's
folder. It is the same process and macOS user as the rest of Hermes, so what keeps the run
off the operator's files is the plugin's list of tools. Other turns can start in this
profile: a cron job can deliver to `bot-chat:triage`, and that turn had a shell on the
Mac itself. So the plugin refuses every tool there outside a triage, and the profile
turns the dangerous toolsets off. The plugin is in both profiles,
because the operator's tap or command runs in the main one, and both use the main one's
`github_triage.db`.

### Building an approved plan

`Build it` or `/triage build ID` posts the draft and has Hermes build it ([ADR 0088](/decisions/0088-hermes-builds-an-approved-plan-in-a-sandbox-of-its-own.md)).
`ship.py` in the same plugin keeps one row for each issue, in the table `ships`:

- **Starting.** The plugin posts to Hermes's own route `github-ship` on loopback, signed
  with `GITHUB_SHIP_WEBHOOK_SECRET`. Each body has an id, because Hermes drops a body that
  it has seen. That also makes a second try safe when the first answer was lost.
- **The run** is in the profile `ship` (`ship_profile.yaml`). The guard allows its shell, its
  files, file reads of its own repository and `github_ship_done`, which opens the pull
  request or answers on it. The repository, the issue and the branch `hermes/issue-N` come
  from the row.
- **The shell needs the profile's own `terminal` section.** A profile inherits nothing from
  the main one, and without the section Hermes runs commands on the Mac itself
  (spike:hermes-ships-an-issue/1). `TERMINAL_ENV` in the environment still says `ssh` then,
  so the guard asks Hermes's `terminal_env`.
- **The sandbox** is the job `hermes-ship-runtime` on port 2223: the image of the main one,
  the volume `hermes_ship_data`, and the Docker network `ship`, which reaches the internet
  and the git push proxy only (spike:hermes-ships-an-issue/3). It has no Terraform.
- **Following.** A thread in the gateway looks once a minute at the open pull requests. It
  counts a failed check by the workflow's name, once for each commit, after all workflows of
  the commit ended. The App may not read checks, so it reads workflow runs. GitHub runs none
  on a pull request with a merge conflict, so `mergeable` counts as one more check, and the
  run merges the base branch.
- **One run for each pull request.** What comes in during a run stays on GitHub until the
  next look after it. The operator's comments get 👀 during a run too, so they know that
  Hermes saw them. A run without an end is given up after three hours.

Hermes answers 404 to a wrong signature and 200 to an event that its filters drop, so
the workflow reads the `status` in the answer and fails on anything but `accepted` or
`duplicate`.

## The Mac's apps

Hermes reads the operator's apps through an MCP server, `mac`, that
`/Applications/MacTools.app` starts
([ADR 0081](/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md)).
The source is `applications/mac-tools/`, and the role `macos_hermes` builds and signs it on
the Mac.

- **A person who opens MacTools gets a window,** `window.swift`. It shows each permission, whether
  Signal and Telegram are set up, the tools, the shortcuts and the certificate. Opening it asks for
  nothing: only its buttons ask macOS, and only one of them reads Signal's secret. It gets the
  tools from `server.py overview`, which never gives a secret. `MacTools serve` runs beside it
  (spike:mac-tools-window/3). `LSUIElement` stays in `Info.plist`, because without it every Maps
  call shows an icon in the Dock.
- **Calendar, Reminders and Contacts** go through Apple's own interfaces, in `main.swift`.
- **Mail, Notes, Messages, WhatsApp and Signal** are databases that `server.py` opens read-only.
  Their layout is not documented and can change with an update.
- **WhatsApp and Signal get messages only while they run.** The tools start one that does not
  run, and tell Hermes to ask again.
- **Signal's database is encrypted.** The app copies the secret of its key from the Keychain to
  `~/Library/Application Support/MacTools/signal-secret` when a person presses the button for
  it. The Keychain itself would ask again after every update of the app
  (spike:hermes-reads-signal-and-telegram/3).
- **Telegram is a sign-in of its own,** with Telethon. Its session file is in the same folder and
  opens the whole account. The chat with Telegram's sign-in codes (777000) cannot be read.
- **Mail drafts and Spotify** go through AppleScript.
- **Shortcuts** run with `/usr/bin/shortcuts`, only from the folder `Hermes` and only after
  `approvals.tools` asked the operator
  ([ADR 0082](/decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md)). The
  command works because Nomad's agent runs in the login session
  (spike:hermes-shortcuts-memos-maps/2).
- **Voice memos become text on the Mac,** with the `transcribe.py` that also does voice notes. One
  call gives 15 minutes (spike:hermes-shortcuts-memos-maps/3).
- **Maps** is MapKit, in `main.swift`. It takes addresses and never the Mac's location. It also
  finds a place for a made-up address, so an answer names both places
  (spike:hermes-shortcuts-memos-maps/1).
- **`mac_tools_guard` keeps the tools for the operator's own messages.** It is a plugin with Hermes's
  `pre_tool_call` hook. Other sessions still see the tool names. The one exception is a scheduled
  job that has only the `mac` tools and whose answer only the operator gets
  ([ADR 0090](/decisions/0090-a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md)).
- **A turn that Hermes starts by itself in the Telegram chat is refused:** a `/loop`, a later round
  of a `/goal`, the end of a background process or of delegated work. Each such start that ran in
  spike:hermes-guard-automatic-turns/2 had a mark on the message in Hermes's private
  `_SESSION_TURN_EVENT`, and no typed message had one. `/goal resume` has one too, so its first round is refused. The
  same test covers `session_search`, changes to a job that reads the Mac, and `steer`, which sends
  text to delegated work that runs with the operator's rights. An update of Hermes can move the private name.
  The plugin then refuses these calls in the chat and says that Hermes did not say who started the turn.
- **The job `morning-brief` is that exception.** `applications/hermes/morning_brief.py` makes or
  repairs it, because `/cron add` cannot name toolsets. The newspaper jobs have a terminal and
  cannot read the Mac. An update of Hermes can move the private code the plugin reads the run's
  record from. The brief then reads nothing and says so.
- **An answer is at most 30,000 characters,** as Hermes holds it. Hermes writes one over 50,000
  into the sandbox (spike:hermes-morning-brief/4).
- **The certificate is in `/opt/nomad/hermes/mac-tools-key/`.** Without it the next build makes
  a new one, and a person has to allow everything again.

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
The refresher writes the token to `$NOMAD_ALLOC_DIR/data/github-token` and mints a
new one once under 20 minutes are left. A Nomad template cannot keep it:
the token's lease cannot be renewed and consul-template re-reads it so late
that hermes could hold 3 minutes. git reads the file through a credential
helper in the file `GIT_CONFIG_SYSTEM` names. The `github` MCP server starts through
`sh -c` with the file's token and is respawned every 15 minutes. The token
must stay out of `/opt/data/.env`, because the gateway reloads that file
over the process environment on every turn. `scripts/github_app_create.py`
creates the App and writes its key straight to Vault's `github/config`.

**Hermes reads credentials from two channels.** The `config` task writes
`/opt/data/.env`. The `hermes` and `dashboard` tasks get a separate `secrets/file.env` with
`env = true`, plus an environment, both from `locals` in the jobspec. The sets differ: `API_SERVER_KEY` exists
only in the process environment. Add a credential to both or
check which one the consuming code reads.

**Config lines that look load-bearing and are not.** `plugins.enabled` does
not select the memory provider, because the plugin scanner skips
`plugins/memory`; `memory.provider` does. Since v0.22.0 the
provider is no longer part of Hermes. The role copies Volcengine's
catalog plugin 2.1.1, pinned by commit, into
`plugins/memory/openviking`, so no start fetches it from GitHub
([ADR 0019](/decisions/0019-hermes-openviking-plugin-built-into-the-image.md)).

**OpenViking is reached through tools only.** `memory.provider:
"openviking_tools"` selects a wrapper in
`applications/hermes/openviking_tools/`, which the
role copies to `plugins/memory/openviking_tools` beside the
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

**Voice notes go through whisper.cpp.** faster-whisper has no build for an Intel Mac, so
`stt.provider` is a command, `transcribe.py`, which turns Telegram's Ogg into WAV with PyAV
and runs `whisper-cli` with the same `base` model. It finds the language itself, as before.
PyAV 19 breaks every transcription (spike:ov-save-skill/8), so 18.1.1 is pinned.

**Hermes works in UTC, and the Mac in Dutch time.** The container had no local time, and the
cron jobs were written for that. `timezone` in `config.yaml` and `TZ` in the job keep it.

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

**Bundled skills shadow ours.** Hermes's `skills_sync.py` copies
bundled skills into `/opt/data/skills/`. Some share names with the IaC
library, and Hermes refuses ambiguous names, which silently broke cron jobs.
`start-hermes.sh` runs it and then deletes the clashing copies.

**The skills bundle is one template on purpose.** Each line is
`<base64 path>|<base64 body>`, generated by a `%{for}` loop inside a heredoc.
A top-level `for` directive emitting blocks is valid Terraform but not valid
HCL to `nomad fmt` (`4aeb2b4`).

**External skills are unpinned.** `external_skills_jasperhg90_ref = "main"`,
and a failed fetch is logged and ignored. The deploy succeeds with those
skills missing.

**The dashboard is admin-grade.** Hermes holds a Nomad token and a GitHub App
token, so the dashboard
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
`hermes-on-macbook` (2026-12-30) moved both jobs from radxa to the MacBook and made
Hermes native. `hermes-update-1-1` (2026-12-31) moved it to hermes-agent v1.1.2, which can ask
before one tool runs (`approvals.tools`), and set the new defaults that act unasked to what
0.23.4 did. `hermes-triages-github-issues` (2026-12-31) added the triage of GitHub issues.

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
