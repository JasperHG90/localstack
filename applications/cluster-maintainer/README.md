# cluster-maintainer

Four agents that look after the cluster, as four programs that share no
credential. They run on a RISC-V board outside Nomad. To ask them something, see
[How to ask the cluster
maintainer](../../docs/how-to/ask-the-cluster-maintainer.md), and to put a
change on the board, [How to deploy the cluster
maintainer](../../docs/how-to/deploy-the-cluster-maintainer.md).

- **orchestrator** is the one you talk to. It asks the diagnostician and the
  maintainer, and starts a check for updates every week. When the maintainer is
  done, it sends a report to your Telegram through Hermes. Any other agent can
  ask it for the last report.
- **diagnostician** answers questions such as "why does openviking keep
  restarting?" from the logs and metrics in OpenObserve. It changes nothing and
  remembers confirmed causes in a Grafeo graph. A critical alert also starts a
  diagnosis, which Hermes sends to your Telegram.
- **analyst** reads the traces of the lab's AI agents. Every day Hermes sends
  you its report: which calls fail, what is slow or costly, and what to improve.
  It changes no agent, and remembers what is normal and which improvements you
  took or refused. When you ask, it [runs an experiment](#experiments) in
  OpenObserve. Only you can ask it something, also through Hermes on Telegram,
  and the orchestrator does not know it.
- **maintainer** compares pinned versions with upstream releases, reads the
  release notes, files issues and opens draft pull requests on this repository.
  It never merges.

They are apart because logs are private and this repository is public. Each
refuses to start when it finds a credential of the others. The orchestrator
reads diagnoses, so the maintainer takes no free text from it: only `check`, or
`update` and the name of a component. It answers with what it filed, never with
words of its model, which a release note could steer. The report holds that answer
([ADR 0075](../../.okf/decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md)).

Traces hold the prompts of every gateway caller, so the analyst holds nothing
that can publish them. Code masks secrets before its model sees a trace. The
report passes a filter like the diagnostician's, and Hermes delivers it without
keeping it ([ADR
0086](../../.okf/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md)).

Hermes may ask the diagnostician, and gets the cause and the next step only: it
has a GitHub token of its own. The maintainer refuses it, since a caller that
can read logs could carry them into a public issue.

OpenObserve hands the diagnostician its critical alerts, and can do nothing else
there. The diagnostician waits two minutes for others, looks into them together,
and its code sends the cause and the next step to Hermes. The text passes the same
filter as an answer to Hermes, and loses its links. Hermes delivers it without
keeping it, because a log line can steer what the model writes ([ADR
0077](../../.okf/decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md)).

Only your messages reach the orchestrator's model. Another agent gets the last
report and whether the maintainer is working, whatever it writes. Hermes can
also send `check`, or `update` and the name of a component ([ADR
0076](../../.okf/decisions/0076-every-agent-may-ask-the-orchestrator-and-only-the-operator-s-words-reach-its-model.md)).
From you those two requests skip the model as well. Under each answer of the
model, code writes what the maintainer is doing, because a model can claim a
start that never happened.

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
  agents["Other agents<br/>[Software System]<br/>Any with a token for agentgateway"]
  sys["Cluster maintainer<br/>[Software System]<br/>Diagnoses the cluster, reports on the AI traces and proposes repository updates"]
  gw["agentgateway<br/>[Software System]<br/>Serves the language and embedding models"]
  oo["OpenObserve<br/>[Software System]<br/>Holds private logs, metrics and traces"]
  nomad["Nomad<br/>[Software System]<br/>Schedules the cluster's jobs"]
  gh["GitHub<br/>[External Software System]<br/>Holds the public repository and upstream releases"]
  op -- "Asks for diagnoses, update checks and what the AI traces show<br/>[A2A over HTTP]" --> sys
  hermes -- "Asks for diagnoses and the last report, starts checks and updates<br/>[A2A over HTTP]" --> sys
  agents -- "Ask for the last report<br/>[A2A over HTTP]" --> sys
  op -- "Reviews and merges pull requests on<br/>[HTTPS]" --> gh
  sys -- "Requests completions and embeddings from<br/>[JSON/HTTPS]" --> gw
  oo -- "Hands in critical alerts<br/>[A2A over HTTP]" --> sys
  sys -- "Sends reports on its work, on alerts and on the AI traces to<br/>[Signed webhook/HTTPS]" --> hermes
  sys -- "Queries logs, metrics and traces from<br/>[SQL and PromQL/HTTPS]" --> oo
  sys -. "Reads job state from, if configured<br/>[JSON/HTTPS]" .-> nomad
  sys -- "Reads the repository and releases from, files issues and draft pull requests on<br/>[REST/HTTPS]" --> gh
  classDef scope fill:#a84f00,color:#fff,stroke:#6b3200
  classDef ext fill:#666,color:#fff,stroke:#333
  classDef lab fill:#fff,color:#000,stroke:#333
  class sys scope
  class gh ext
  class op,hermes,agents,gw,oo,nomad lab
```

Inside it, each agent has a proxy of its own. The colors mean the same.

```mermaid
---
title: Container diagram for the cluster maintainer
---
flowchart TB
  op["Operator<br/>[Person]<br/>Runs the homelab"]
  hermes["Hermes<br/>[Software System]<br/>The operator's assistant"]
  agents["Other agents<br/>[Software System]<br/>Any with a token for agentgateway"]
  subgraph sys ["Cluster maintainer [Software System]"]
    orch["Orchestrator<br/>[Container: Go, sandboxed]<br/>Asks the diagnostician and the maintainer, and starts a weekly check.<br/>Holds a token for each of them"]
    opx["Orchestrator's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
    diag["Diagnostician<br/>[Container: Go, sandboxed]<br/>Finds causes in logs and metrics.<br/>Holds the OpenObserve login"]
    ana["Analyst<br/>[Container: Go, sandboxed]<br/>Answers questions on the AI traces.<br/>Runs experiments when the operator asks.<br/>Holds a login for traces, scores and its own evals"]
    maint["Maintainer<br/>[Container: Go, sandboxed]<br/>Proposes updates, as a server or one check.<br/>Holds the GitHub token"]
    db[("Memory<br/>[Container: Grafeo files]<br/>Confirmed causes and conversations")]
    adb[("Analyst's memory<br/>[Container: Grafeo files]<br/>What is normal, decisions and sent reports")]
    apx["Analyst's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
    dpx["Diagnostician's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
    mpx["Maintainer's proxy<br/>[Container: Go]<br/>Passes only its allowed hosts"]
  end
  oo["OpenObserve<br/>[Software System]<br/>Holds private logs, metrics and traces"]
  nomad["Nomad<br/>[Software System]<br/>Schedules the cluster's jobs"]
  gw["agentgateway<br/>[Software System]<br/>Serves the language and embedding models"]
  gh["GitHub<br/>[External Software System]<br/>Holds the public repository and upstream releases"]
  hermes -- "Asks for a diagnosis<br/>[A2A over HTTP]" --> diag
  hermes -- "Asks for the last report, a check or one update<br/>[A2A over HTTP]" --> orch
  agents -- "Ask for the last report<br/>[A2A over HTTP]" --> orch
  op -- "Asks for diagnoses, updates and results<br/>[A2A over HTTP]" --> orch
  op -- "Can also ask directly<br/>[A2A over HTTP]" --> diag
  op -- "Can also ask directly<br/>[A2A over HTTP]" --> maint
  op -- "Asks about the AI traces<br/>[A2A over HTTP]" --> ana
  ana -- "Reads and writes conclusions and conversations in<br/>[embedded C library]" --> adb
  ana -- "Sends every outgoing request through<br/>[HTTP proxy, Unix socket]" --> apx
  apx -- "Forwards trace and score queries to<br/>[HTTPS]" --> oo
  apx -- "Forwards completion and embedding requests to<br/>[HTTPS]" --> gw
  apx -- "Forwards daily reports, through agentgateway, to<br/>[Signed webhook/HTTPS]" --> hermes
  orch -- "Sends every outgoing request through<br/>[HTTP proxy, Unix socket]" --> opx
  opx -- "Forwards questions to<br/>[A2A over HTTP]" --> diag
  opx -- "Forwards check or update tasks to<br/>[A2A over HTTP]" --> maint
  opx -- "Forwards completion requests to<br/>[HTTPS]" --> gw
  opx -- "Forwards reports, through agentgateway, to<br/>[Signed webhook/HTTPS]" --> hermes
  op -- "Reviews and merges pull requests on<br/>[HTTPS]" --> gh
  oo -- "Hands in critical alerts, through agentgateway<br/>[A2A over HTTP]" --> diag
  dpx -- "Forwards reports on alerts, through agentgateway, to<br/>[Signed webhook/HTTPS]" --> hermes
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
  class orch,opx,diag,ana,maint,db,adb,dpx,apx,mpx scope
  class gh ext
  class op,hermes,agents,gw,oo,nomad lab
```

| Path | Holds |
|---|---|
| `cmd/` | the four programs, `proxy`, their only way out, and `fakes`, which plays the outside world on a laptop |
| `internal/orchestrator` | who may ask for what, the ways to the diagnostician and the maintainer, and the reports |
| `internal/diagnostician` | the log and metric tools, and the alerts |
| `internal/analyst` | the trace and score queries, their masking, the daily report, and the experiments with their limits |
| `internal/memory` | the Grafeo graph that the diagnostician and the analyst each have one of |
| `internal/shown` | what a model was shown, to find copies of it in an answer |
| `internal/schedule` | the daily and weekly times |
| `internal/maintainer` | the GitHub tools and their limits |
| `internal/components` | `components.yaml`, the versions the maintainer watches. The orchestrator and the diagnostician know the names |
| `internal/sandbox` | the limits a program puts on itself, and the attacks that test them |
| `internal/report` | signs a report and sends it to Hermes, again when it is refused |
| `internal/server` | who may call over A2A, the protocol agents use to call each other |
| `internal/agent`, `internal/api`, `internal/secrets`, `internal/settings` | the parts they share |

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

An open listener could be turned into an outgoing connection, so the program may
connect only to an address shorter than any internet address. That leaves
`PROXY_SOCKET` a path of at most 12 characters.

This needs Linux 6.2 or newer (Landlock ABI 3). On an older kernel the programs
refuse to start. ADR 0070 and ADR 0071 say why.

Run the images with a read-only file system, no capabilities and
`no-new-privileges`, as `images_test.py` does. They run without root already.

## Run it on your machine

You need Docker with Compose, `just`, and Linux 6.2 or newer under Docker.

```sh
just ask "why does web restart?"   # build, start and ask the orchestrator
just ask "check for updates"       # start a check, which runs on by itself
just ask "what was the result?"    # and what came of it
just check                         # one check right away, printing what it would file
just logs -f                       # follow every program
just down                          # stop. `just down -v` also wipes the memory
```

These are the images a node would run, with their sandbox on. A program called
`fakes` plays OpenObserve, GitHub, the model and Hermes, so this needs no
credential and reaches nothing outside. The fake model follows a script and
looks only for the words `update` and `result` in your question. Name another
agent to skip the orchestrator: `just ask "why?" diagnostician`. That is the
only way to the analyst: `just ask "what failed today?" analyst`.

Put `mode=live` first to use the real model, logs and repository:

```sh
just mode=live ask "is anything unhealthy right now?"
just mode=live check
just mode=live down
```

Live mode files nothing on GitHub: `DRY_RUN` is always set, and the maintainer
prints each issue and pull request instead. It has a memory of its own, apart from
the fakes' one. Your question and the log lines it finds go to the model that
`compose.live.yaml` names. Put these files in `local/live/`, which git ignores:

| File | Holds |
|---|---|
| `gateway-token` in each of `orchestrator/`, `diagnostician/`, `analyst/` and `maintainer/` | the output of `vault read -field=token identity/oidc/token/agentgateway-operator`, which lasts a day, or a virtual key. A Vault login token is refused |
| `diagnostician/openobserve-login` | `user:password` of an OpenObserve user that cannot read traces. The built-in `viewer` role can, so it will not do |
| `orchestrator/report-secret` | `report-secret` from Vault's `default/cluster-maintainer/orchestrator`. Reports then go to your real Telegram |
| `diagnostician/report-secret` | the same field of `default/cluster-maintainer/diagnostician`. Only an alert makes it send |
| `analyst/openobserve-login` | `user:password` of an OpenObserve user that reads traces and scores. For experiments it also needs the grants of `openobserve_cluster_analyst_login` in `deployments/applications/secrets.tf` |
| `analyst/report-secret` | the same field of `default/cluster-maintainer/analyst`. It signs the daily report, which is off |
| `maintainer/github-token` | a fine-grained GitHub token that can only read this repository |

The riscv64 images need a board, since the emulator has no Landlock: see [Test](#test).

## On the board

`compose.board.yaml` goes on top of `compose.yaml` and `compose.live.yaml`. It
restarts the programs after a reboot, takes the credentials from
`/etc/cluster-maintainer/`, and gives the orchestrator, the diagnostician and
the analyst a fixed address, because systemd forwards agentgateway's calls to
them. Prometheus comes the same way and reads `/metrics`: the tasks that ended,
by caller and result, and the seconds they took. The orchestrator adds the
maintainer's work by how it ended, and the reports on it. That page asks for no
token. `DRY_RUN` stays set. The maintainer is behind the profile `maintainer`,
which the playbook turns on once Vault holds a GitHub token. Until then the
orchestrator answers update questions with an error.

## Test

```sh
just test          # format check, vet and every test that needs no Grafeo library
just test-memory   # the tests of the memory and the agents that have one, with the real library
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

`just images` builds the five images, and `just images linux/riscv64` builds
them for a RISC-V board. The first riscv64 build compiles Grafeo, which takes
minutes. `just grafeo` and then `just test-board` run the tests of the memory,
the diagnostician and the analyst on emulated riscv64. The emulator has neither
Landlock nor seccomp, so test the riscv64 sandbox on a board. This builds the
images here, copies them over ssh and runs the attacks there:

```sh
just test-sandbox-on orangepi@192.168.2.48
```

The board needs Docker and an ssh login that asks for no password, for a user in
the `docker` group. It needs no credential of the lab.

## Settings

Environment variables. Files hold credentials, so that they can be replaced
while a program runs.

| Program | Required | Optional |
|---|---|---|
| all four | `LISTEN_ADDR`, `PUBLIC_URL`, `CALLERS_FILE` (`name:token` lines), `MODEL_URL`, `MODEL`, `GATEWAY_TOKEN_FILE`, `PROXY_SOCKET` | |
| orchestrator | `DIAGNOSTICIAN_URL`, `DIAGNOSTICIAN_TOKEN_FILE`, `MAINTAINER_URL`, `MAINTAINER_TOKEN_FILE`, `CHECK_AT` (weekday and time in UTC, such as `Mon 06:00`), `REPORT_URL`, `REPORT_SECRET_FILE` (signs the reports) | |
| diagnostician | `EMBEDDING_MODEL`, `MEMORY_DIR`, `OPENOBSERVE_URL` (ends in `/api/default`), `OPENOBSERVE_LOGIN_FILE` (`user:password`), `REPORT_URL`, `REPORT_SECRET_FILE` (signs the reports on alerts) | `NOMAD_URL`, `NOMAD_TOKEN_FILE` |
| analyst | `EMBEDDING_MODEL`, `MEMORY_DIR`, `OPENOBSERVE_URL` and `OPENOBSERVE_LOGIN_FILE` (as above), `REPORT_URL`, `REPORT_SECRET_FILE` (signs the daily report) | `REPORT_AT` (time of day in UTC, such as `05:00`. Without it the analyst sends no daily report, as on the board) |
| maintainer | `GITHUB_REPO`, `GITHUB_TOKEN_FILE` | `DRY_RUN` (prints what it would file, and files nothing), `GITHUB_API_URL` and `GITHUB_ARCHIVE_URL` (another address needs `DRY_RUN`) |
| proxy | `PROXY_SOCKET`, `ALLOWED_HOSTS` (`host:port` entries joined by commas) | |

`maintainer check` does one check for updates and exits. It needs neither
`LISTEN_ADDR`, `PUBLIC_URL` nor `CALLERS_FILE`.

## Experiments

In a conversation, the analyst can test an improvement in OpenObserve. The daily
report can only propose one.

| It makes | Limit |
|---|---|
| score configs, scorers and prompts | the name starts with `analyst_`, and the model with `ollama/`. It cannot change them later |
| copies of real calls, in the dataset `analyst_items` | 200 items, deleted ones included. A call that holds a known form of secret is left out |
| experiments | 100 model calls each |
| single tries in the playground | together with the experiments, 300 model calls a day (UTC) |

The program counts calls before a run starts, as OpenObserve estimates them. When
OpenObserve repeats a call that failed, that comes on top.

The calls it used are in `model-calls.json` in `MEMORY_DIR`. When that file
cannot be read, nothing starts.

An item is the whole input and answer of a call. An experiment sends it to a
model outside the lab. **Treat every copy as permanent.** Tests on a local
OpenObserve v1.2.0 showed what deleting does:

- A deleted item is only hidden. Its text stays in the database and in older
  versions of the dataset.
- The text also stays in the results of each experiment that used the item.
  Delete the experiment in OpenObserve to remove those results.
- A dataset that ever held an item cannot be deleted.

To hide an item, open the dataset `analyst_items` in OpenObserve and delete the
item there. When the 200 are used up, the analyst needs a new dataset:
rename it in `internal/analyst/evals.go`, in
`deployments/applications/openobserve/evals/datasets/` and in `secrets.tf`.

[ADR 0089](../../.okf/decisions/0089-the-trace-analyst-makes-its-own-evals.md)
says why it is allowed to do this.

## Know before you change it

- A program may read the whole folder of each `*_FILE` setting. Keep nothing else
  there.
- The proxy's socket folder must hold nothing but the socket, and no other
  container may share it: a socket passed over it would skip the limits.
- Grafeo gets a fixed 256 MiB (`memoryLimit`), because inside the sandbox it
  cannot see the container's limit.
- The diagnostician's OpenObserve login must not read traces. They hold the raw
  prompts of every gateway caller.
- What the analyst's queries return is masked by the pattern in
  `internal/analyst/traces.go`, a copy of the gateway's. It knows formats such
  as API keys. A password in plain words reaches the model.
- The analyst's own calls are left out of its queries by its caller name, so its
  gateway key must stay `cluster-analyst`.
- OpenObserve does not know the analyst's prefix, models or limits. Only
  `internal/analyst/evals.go` and `budget.go` hold it to them.
- The daily report is off. With `REPORT_AT` set, a report that is due while the
  analyst is down is skipped until the next day. When the traces cannot be read,
  the report says so.
- A reply on Telegram goes to Hermes, which does not keep the report. Tell the
  analyst itself which improvement you took. Each new conversation with it
  starts from the last report.
- Only the callers `operator` and `orchestrator` get a whole diagnosis. Any other
  name gets the cause and the next step. A part is withheld when it holds a secret,
  five words in a row from the logs, or a whole log line of three words or more.
  Other punctuation, spacing, letter case or color codes do not hide a copy.
- Hermes can publish what it gets, and four things still get through: a log line
  in other words, a piece shorter than five words, a whole line of one or two
  words, and the names of jobs and nodes.
- Start with an empty memory if yours is older than this rule. The diagnostician
  now refuses to remember a conclusion that copies the logs or an earlier message,
  and an old one may do so.
- A fact is saved only about a job or node that Nomad's job list, the logs of the
  last three days or the metric `up` knows. One of them that is down does not
  count against the name.
- The maintainer may move a watched version, and edit Markdown under `docs/`.
  Anything else it files as an issue. Job files stay out: a job's name decides
  which secrets it may read.
- In the maintainer's callers file, only the name `orchestrator` is held to fixed
  tasks. Under another name the orchestrator could send it free text.
- Give each caller another token for each agent. An agent can read its own callers
  file, so with one token for all it could pose as the operator at the next one.
- In the orchestrator's callers file, only `operator` reaches the model, and
  only `operator` and `hermes` start work. The gateway shows it the token of
  `agent` for every caller without one of its own.
- The maintainer's log holds the words of its model, which a release note can
  steer.
- The orchestrator and the maintainer keep nothing on disk. A check that is due
  while the orchestrator is down, or while the maintainer is busy or does not
  answer, is skipped until the next week. In the last two cases you get a report that
  says so. A running check is lost when the maintainer restarts, and that is reported
  too. When the orchestrator restarts, it forgets the last report, and no report
  follows a check that was running.
- The report enters Hermes's chat as if you had said it. Put nothing in the
  maintainer's answer that a model wrote.
- The diagnostician's report on an alert must not enter that chat. Give it no
  secret of the orchestrator's: with that one it could.
- In the diagnostician's callers file, only `openobserve` hands in alerts. One
  alert is its name and its filled-in text. It starts one diagnosis in four hours,
  counted from its arrival, also when that diagnosis fails.
- The diagnostician keeps the alerts in memory. When it restarts, a waiting or
  running diagnosis is lost, and an alert that repeats starts a new one.
- The filter covers links with a scheme, such as `https://`, and Markdown links.
  A bare host name stays, and Telegram may still make a link of it.
- One run files at most 20 items (`maxWrites`). The report names what the
  maintainer still tried to file after that, and what GitHub refused.
- A new part that the programs share must not bring in an agent's package.
  `programs_test.go` checks the imports.
